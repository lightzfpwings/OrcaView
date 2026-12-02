"""Build molecular-orbital and Cube surfaces at a requested isovalue and quality."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from itertools import product
import math
from operator import itemgetter

from orcaview.core.units import BOHR_IN_ANGSTROM
from orcaview.core.volume_grid import VolumeGrid

from ._gaussian_grid import _GaussianSampler, sample_grid
from ._grid_interpolation import _interpolator
from ._isosurface_mesh import OrbitalSurface, _CORNERS, _SurfaceMesh, _crossing_cells, _surface
from ._numeric import _check_cancel, np
from .orbital_basis import orbital_expansion


@dataclass(frozen=True)
class SurfaceQuality:
    label: str
    max_intervals: int
    spacing_bohr: float
    min_intervals: int
    cube_subdivisions: int


# Display order is shared with the viewer. "fine" is the saved key for the highest setting.
SURFACE_QUALITIES = {
    "coarse": SurfaceQuality("Coarse", 52, .25, 24, 2),
    "standard": SurfaceQuality("Standard", 76, .17, 36, 3),
    "smooth": SurfaceQuality("Smooth", 100, .12, 48, 4),
    "fine": SurfaceQuality("Best", 128, .09, 64, 5),
}


def _orbital_axes(expansion, level, quality):
    # A primitive contributes at most A r^l exp(-a r^2). Outside the union
    # of these boxes their summed absolute contribution is below the isovalue.
    # This encloses outer lobes even when the field is small near the nuclei.
    count = sum(len(primitives) for _, primitives, _ in expansion)
    lower, upper = [math.inf]*3, [-math.inf]*3
    for center, primitives, terms in expansion:
        half_l = .5*sum(terms[0][0])
        angular_bound = sum(abs(v) for _, v in terms)
        for exponent, weight in primitives:
            if not weight:
                continue
            log_bound = (math.log(abs(weight)) + math.log(angular_bound) + math.log(count)
                         - math.log(level) - half_l*math.log(exponent))
            outside = log_bound
            if half_l:
                # In s=a*r^2 the envelope peaks at s=l/2. Find its outer crossing.
                inside = half_l
                if log_bound + half_l*math.log(inside) <= inside:
                    continue
                outside = max(inside+1, log_bound)
                while log_bound + half_l*math.log(outside) > outside:
                    outside *= 2
                for _ in range(24):
                    mid = (inside+outside)/2
                    if log_bound + half_l*math.log(mid) > mid:
                        inside = mid
                    else:
                        outside = mid
            if outside <= 0:
                continue
            radius = math.sqrt(outside/exponent)
            for k, coord in enumerate(center):
                lower[k] = min(lower[k], coord-radius)
                upper[k] = max(upper[k], coord+radius)
    if lower[0] == math.inf:
        return ()
    width = max(hi-lo for lo, hi in zip(lower, upper))
    preset = SURFACE_QUALITIES[quality]
    step = max(width/preset.max_intervals, min(preset.spacing_bohr, width/preset.min_intervals))
    axes = []
    for lo, hi in zip(lower, upper):
        half = math.ceil(.5*(hi-lo)/step) + 2
        axes.append(tuple((lo+hi)/2 + i*step for i in range(-half, half+1)))
    return axes


def _check_settings(level, quality):
    if not math.isfinite(level) or level <= 0:
        raise ValueError("The isovalue must be positive.")
    if quality not in SURFACE_QUALITIES:
        raise ValueError("Unknown surface quality.")


def _cartesian_lattice(axes):
    origin = tuple(axis[0]*BOHR_IN_ANGSTROM for axis in axes)
    steps = tuple(tuple((axis[1]-axis[0])*BOHR_IN_ANGSTROM if j == k else 0. for j in range(3))
                  for k, axis in enumerate(axes))
    return VolumeGrid(tuple(map(len, axes)), origin, steps)


def _enclosed_phases(field, level):
    """A phase below threshold on all six walls can be remeshed without a seam."""
    walls = (field[0], field[-1], field[:, 0], field[:, -1], field[:, :, 0], field[:, :, -1])
    phases = set()
    if all(w.max() < level for w in walls):
        phases.add(1)
    if all(w.min() > -level for w in walls):
        phases.add(-1)
    return phases


def _refine_nuclear_lobes(sampler, axes, lattice, level, quality, cancel):
    step = axes[0][1]-axes[0][0]
    target = SURFACE_QUALITIES[quality].spacing_bohr * .60
    factor = math.ceil(step/target)
    field = sampler.sample(axes, cancel)
    base_mesh = _SurfaceMesh(lattice, lambda x, y, z: field[x, y, z])
    # Limit the local spacing by physical size even for widely separated fragments.
    # The local boxes follow coarse grid planes so both meshes agree about ownership.
    masks = {sign: np.zeros(tuple(n-1 for n in lattice.shape), dtype=bool) for sign in (1, -1)}
    for center in sampler.nuclei:
        _check_cancel(cancel)
        # A neighboring lobe may intersect a large box, even when a smaller box
        # encloses this nucleus's surface. Choose a separate closed box for each phase.
        candidates = []
        previous = None
        width = 1.15
        while width > 0:
            bounds = tuple((max(0, bisect_right(axis, c-width)-1), min(len(axis)-1, bisect_left(axis, c+width)))
                           for axis, c in zip(axes, center))
            width -= step/2
            if bounds == previous or any(b <= a or (b-a)*factor > 72 for a, b in bounds):
                continue
            previous = bounds
            cells = tuple(slice(a, b) for a, b in bounds)
            nodes = tuple(slice(a, b+1) for a, b in bounds)
            phases = {s for s in _enclosed_phases(field[nodes], level) if not masks[s][cells].all()}
            if phases:
                candidates.append((bounds, phases))
        if not candidates:
            continue
        outer, _ = candidates[0]
        local_axes = [np.linspace(axis[a], axis[b], (b-a)*factor+1) for axis, (a, b) in zip(axes, outer)]
        fine = sampler.sample(local_axes, cancel, level)
        if fine is None:
            continue
        local = _cartesian_lattice(local_axes)
        mesh = _SurfaceMesh(local, lambda x, y, z: fine[x, y, z], output=base_mesh)
        remaining = {1, -1}
        for bounds, phases in candidates:
            phases = phases & remaining
            if not phases:
                continue
            start = tuple((a-lo)*factor for (a, b), (lo, _) in zip(bounds, outer))
            nodes = tuple(slice(k, k+(b-a)*factor+1) for k, (a, b) in zip(start, bounds))
            patch = fine[nodes]
            phases &= _enclosed_phases(patch, level)
            if not phases:
                continue
            for x, y, z, corners in _crossing_cells(patch, patch.shape, level, cancel):
                cell = (bounds[0][0]+x//factor, bounds[1][0]+y//factor, bounds[2][0]+z//factor)
                signs = [s for s in phases if not masks[s][cell]]
                mesh.add_cell(start[0]+x, start[1]+y, start[2]+z, corners, level, signs)
            for s in phases:
                masks[s][tuple(slice(a, b) for a, b in bounds)] = True
            remaining -= phases
            if not remaining:
                break
    for x, y, z, corners in _crossing_cells(field, lattice.shape, level, cancel):
        signs = [s for s in (1, -1) if not masks[s][x, y, z]]
        base_mesh.add_cell(x, y, z, corners, level, signs)
    return base_mesh.finish()


def make_orbital_surface(wave, index, level=.05, cancel=None, *, quality="standard"):
    _check_settings(level, quality)
    _check_cancel(cancel)
    expansion = orbital_expansion(wave.shells, wave.orbitals[index].coefficients)
    axes = _orbital_axes(expansion, level, quality)
    if not axes:
        return OrbitalSurface((), (), False)
    lattice = _cartesian_lattice(axes)
    if np is not None and axes[0][1]-axes[0][0] > 1.25*SURFACE_QUALITIES[quality].spacing_bohr:
        return _refine_nuclear_lobes(_GaussianSampler(expansion, cancel), axes, lattice, level, quality, cancel)
    return _surface(sample_grid(expansion, axes, cancel), lattice, level, cancel)


def make_cube_surface(cube, index, level=.05, cancel=None, *, quality="standard"):
    _check_settings(level, quality)
    grid, field = cube.grid, cube.fields[index]
    if not any(field.minimum < iso <= field.maximum for iso in (level, -level)):
        return OrbitalSurface((), (), False)
    preset = SURFACE_QUALITIES[quality]
    native_spacing = max(math.hypot(*step) for step in grid.steps)
    factor = min(preset.cube_subdivisions, max(1, math.ceil(native_spacing/(preset.spacing_bohr*BOHR_IN_ANGSTROM))))
    if factor == 1:
        return _surface(field.values, grid, level, cancel)
    shape = tuple((n-1)*factor+1 for n in grid.shape)
    fine = VolumeGrid(shape, grid.origin, tuple(tuple(c/factor for c in step) for step in grid.steps))
    sample = _interpolator(field.values, grid.shape, factor)
    mesh = _SurfaceMesh(fine, sample)
    width = factor+1
    nodes = tuple(product(range(width), repeat=3))
    # Every native cell uses the same corner indices in its interpolated block.
    subcells = []
    for a, b, c in product(range(factor), repeat=3):
        indices = (((a+i)*width+b+j)*width+c+k for i, j, k in _CORNERS)
        subcells.append((a, b, c, itemgetter(*indices)))
    for x, y, z, _ in _crossing_cells(field.values, grid.shape, level, cancel):
        # The monotone filter stays within the native cell's eight sample
        # extrema. Only crossing cells need interpolation, even on large grids.
        _check_cancel(cancel)
        fx, fy, fz = x*factor, y*factor, z*factor
        block = [sample(fx+a, fy+b, fz+c) for a, b, c in nodes]
        for a, b, c, corners in subcells:
            mesh.add_cell(fx+a, fy+b, fz+c, corners(block), level)
    return mesh.finish()
