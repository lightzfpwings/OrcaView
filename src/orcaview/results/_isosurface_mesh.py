"""Extract signed isosurfaces on affine grids with consistent cell crossings."""

from dataclasses import dataclass
from functools import lru_cache
import math

from ._grid_interpolation import _hermite_crossing, _slope
from ._numeric import _check_cancel, np


@dataclass(frozen=True)
class OrbitalSurface:
    vertices: tuple  # Cartesian angstroms
    faces: tuple     # three or four outward-wound indices, then phase (+1 or -1)
    clipped: bool
    normals: tuple = ()  # unit Cartesian field gradients, oriented out of each lobe
    potential: tuple = ()  # ESP in Eh/e at each density-surface vertex, when mapped
    color_limit: float = 0.  # symmetric ESP color range in Eh/e


_CORNERS = tuple((x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1))
# Face rings are oriented out of the cell. Opposite faces share a diagonal
# even when the bilinear saddle lies exactly on the requested level.
_FACE_RINGS = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
               (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))


@lru_cache(maxsize=1024)
def _contours(mask, diagonals=0):
    """Join face crossings into cell contours, using a shared edge at every seam."""
    links = {}
    for i, ring in enumerate(_FACE_RINGS):
        cuts = []
        for j, a in enumerate(ring):
            b = ring[(j+1) % 4]
            inside = bool(mask & (1 << a))
            if inside != bool(mask & (1 << b)):
                cuts.append(((min(a, b), max(a, b)), inside))
        if len(cuts) == 4 and not diagonals & (1 << i):
            cuts = cuts[1:]+cuts[:1]
        for (u, outgoing), (v, _) in zip(cuts[::2], cuts[1::2]):
            if outgoing:
                links[v] = u
            else:
                links[u] = v
    loops = []
    while links:
        first = edge = next(iter(links))
        loop = []
        while True:
            loop.append(edge)
            edge = links.pop(edge)
            if edge == first:
                break
        loops.append(tuple(loop))
    return tuple(loops)


_SADDLES = tuple(tuple(i for i, (a, b, c, d) in enumerate(_FACE_RINGS)
                       if (mask >> a & 1) == (mask >> c & 1) != (mask >> b & 1) == (mask >> d & 1))
                 for mask in range(256))


def _plane_bands(plane, level):
    # A cell crosses a level exactly when its corners occupy different bands.
    bands = (plane >= -level).astype(np.uint8)
    bands += plane >= level
    anchor = bands[:-1, :-1]
    mixed = (anchor != bands[1:, :-1]) | (anchor != bands[:-1, 1:]) | (anchor != bands[1:, 1:])
    return anchor, mixed


def _crossing_cells(values, shape, level, cancel):
    nx, ny, nz = shape
    sx, sy = ny*nz, nz
    if np is not None:
        field = np.asarray(values).reshape(shape)
        near, near_mixed = _plane_bands(field[0], level)
        for x in range(nx-1):
            _check_cancel(cancel)
            far, far_mixed = _plane_bands(field[x+1], level)
            ys, zs = np.nonzero(near_mixed | far_mixed | (near != far))
            if ys.size:
                slab = field[x:x+2]
                corners = [slab[a, b:b+ny-1, c:c+nz-1] for a, b, c in _CORNERS]
                for y, z in zip(ys.tolist(), zs.tolist()):
                    yield x, y, z, tuple(float(part[y, z]) for part in corners)
            near, near_mixed = far, far_mixed
        return
    for x in range(nx-1):
        _check_cancel(cancel)
        for y in range(ny-1):
            base = x*sx + y*sy
            # Bounds of successive xy planes spare most cells in empty space.
            a, b, c, d = values[base], values[base+sy], values[base+sx], values[base+sx+sy]
            low, high = min(a, b, c, d), max(a, b, c, d)
            for z in range(nz-1):
                i = base+z+1
                aa, bb, cc, dd = values[i], values[i+sy], values[i+sx], values[i+sx+sy]
                next_low, next_high = min(aa, bb, cc, dd), max(aa, bb, cc, dd)
                lo, hi = min(low, next_low), max(high, next_high)
                if lo < level <= hi or lo < -level <= hi:
                    yield x, y, z, (a, aa, b, bb, c, cc, d, dd)
                a, b, c, d = aa, bb, cc, dd
                low, high = next_low, next_high


class _SurfaceMesh:
    """Indexed Marching Cubes with consistent face saddles and interpolated field normals."""

    def __init__(self, lattice, sample, *, output=None):
        self.lattice, self.sample = lattice, sample
        _, ny, nz = lattice.shape
        self.strides = (ny*nz, nz, 1)
        self.offsets = tuple((x*ny+y)*nz+z for x, y, z in _CORNERS)
        # Closed local patches use the final mesh's indices and keep their own edge cache.
        if output is None:
            self.vertices, self.normals, self.faces = [], [], []
        else:
            self.vertices, self.normals, self.faces = output.vertices, output.normals, output.faces
        self.edges = {1: {}, -1: {}}
        self.gradients = {}
        self.clipped = False

    def _gradient(self, i, position):
        if i not in self.gradients:
            partials = []
            for axis, (k, count) in enumerate(zip(position, self.lattice.shape)):
                left, right = list(position), list(position)
                left[axis], right[axis] = max(0, k-1), min(count-1, k+1)
                partials.append((self.sample(*right)-self.sample(*left))/(right[axis]-left[axis]))
            self.gradients[i] = tuple(sum(p*r for p, r in zip(partials, col)) for col in zip(*self.lattice.reciprocal))
        return self.gradients[i]

    def _vertex(self, cell, base, values, m, n, iso, sign):
        i, j = base+self.offsets[m], base+self.offsets[n]
        t = (iso-values[m])/(values[n]-values[m])
        key = (i, i) if t == 0 else (j, j) if t == 1 else (i, j)
        edges = self.edges[sign]
        if key not in edges:
            start = tuple(a+b for a, b in zip(cell, _CORNERS[m]))
            end = tuple(a+b for a, b in zip(cell, _CORNERS[n]))
            if 0 < t < 1:
                axis = {4: 0, 2: 1, 1: 2}[n-m]
                delta = float(values[n]-values[m])
                left, right = list(start), list(end)
                left[axis] -= 1
                right[axis] += 1
                a = _slope(values[m]-self.sample(*left), delta)/delta if left[axis] >= 0 else 1.
                b = _slope(delta, self.sample(*right)-values[n])/delta if right[axis] < self.lattice.shape[axis] else 1.
                t = _hermite_crossing(t, a, b)
            point = tuple(u+(v-u)*t for u, v in zip(start, end))
            normals = zip(self._gradient(i, start), self._gradient(j, end))
            g = tuple(-sign*(u+(v-u)*t) for u, v in normals)
            length = math.hypot(*g) or 1.
            edges[key] = len(self.vertices)
            self.vertices.append(self.lattice.point(*point))
            self.normals.append(tuple(v/length for v in g))
            if any(v == 0 or v == size-1 for v, size in zip(point, self.lattice.shape)):
                self.clipped = True
        return edges[key]

    def add_cell(self, x, y, z, values, level, signs=(1, -1)):
        low, high = min(values), max(values)
        base = x*self.strides[0] + y*self.strides[1] + z
        for sign in signs:
            iso = sign*level
            if not low < iso <= high:
                continue
            mask = sum(1 << k for k, val in enumerate(values) if val >= iso)
            if sign < 0:
                mask ^= 255
            diagonals = 0
            for k in _SADDLES[mask]:
                a, b, c, d = (values[v]-iso for v in _FACE_RINGS[k])
                if a*c >= b*d:
                    diagonals |= 1 << k
            for polygon in _contours(mask, diagonals):
                indices = [self._vertex((x, y, z), base, values, a, b, iso, sign) for a, b in polygon]
                # An exact vertex-level crossing can collapse two edges to one point.
                face = tuple(dict.fromkeys(indices))
                if len(face) >= 3:
                    if self.lattice.determinant < 0:
                        face = face[::-1]
                    if len(face) <= 4:
                        self.faces.append((*face, sign))
                    else:
                        # A center fan follows the entire contour of a nonplanar cell.
                        center = len(self.vertices)
                        self.vertices.append(tuple(sum(v)/len(face) for v in zip(*(self.vertices[i] for i in face))))
                        normal = tuple(sum(v) for v in zip(*(self.normals[i] for i in face)))
                        length = math.hypot(*normal) or 1.
                        self.normals.append(tuple(v/length for v in normal))
                        self.faces.extend((a, b, center, sign) for a, b in zip(face, face[1:]+face[:1]))

    def finish(self):
        return OrbitalSurface(tuple(self.vertices), tuple(self.faces), self.clipped, tuple(self.normals))


def _surface(values, lattice, level, cancel):
    _, ny, nz = lattice.shape
    mesh = _SurfaceMesh(lattice, lambda x, y, z: values[(x*ny+y)*nz+z])
    for x, y, z, corners in _crossing_cells(values, lattice.shape, level, cancel):
        mesh.add_cell(x, y, z, corners, level)
    return mesh.finish()
