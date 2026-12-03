"""Select a standard 3D view and transform coordinates into its camera frame."""

from functools import lru_cache
from itertools import combinations
import math

from orcaview.core._vectors import cross, dot, unit


CARTESIAN_AXES = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))
AXIS_COLORS = ("#AC534C", "#397E60", "#386FA7")

# Rows are screen right, screen up and depth toward the observer.
_X, _Y, _Z = CARTESIAN_AXES
AXIS_VIEWS = {"x": (_Y, _Z, _X), "y": ((-1., 0., 0.), _Z, _Y), "z": CARTESIAN_AXES}


def _octant_view(x_sign):
    toward = unit((x_sign, 1., 1.))
    right = unit(cross(_Z, toward))
    return right, cross(toward, right), toward


# Prefer the familiar +Z view when projected overlap is the same.
_STANDARD_VIEWS = (AXIS_VIEWS["z"], AXIS_VIEWS["x"], AXIS_VIEWS["y"], _octant_view(1.), _octant_view(-1.))


def principal_frame(direction):
    """Rows of a right-handed basis, expressed in the input coordinate system."""
    if direction is None:
        return CARTESIAN_AXES
    # Keep the input x direction as far as the new z direction allows.
    reference = CARTESIAN_AXES[0] if abs(direction[0]) < 0.95 else CARTESIAN_AXES[1]
    component = sum(a * b for a, b in zip(reference, direction))
    projected = tuple(a - component * b for a, b in zip(reference, direction))
    length = math.hypot(*projected)
    x = tuple(value / length for value in projected)
    a, b, c = direction
    y = (b * x[2] - c * x[1], c * x[0] - a * x[2], a * x[1] - b * x[0])
    return x, y, direction


def in_frame(rows, x, y, z):
    right, up, depth = rows
    point = (x, y, z)
    return dot(right, point), dot(up, point), dot(depth, point)


def orbit(x, y, z, yaw, pitch):
    x, z = x * math.cos(yaw) + z * math.sin(yaw), -x * math.sin(yaw) + z * math.cos(yaw)
    y, z = y * math.cos(pitch) - z * math.sin(pitch), y * math.sin(pitch) + z * math.cos(pitch)
    return x, y, z


ORBIT_RADIANS_PER_PIXEL = .012


def _visibility_pairs(atoms, bonds, points):
    indices = range(len(atoms))
    # Keep every bond in large structures so a ligand above an otherwise flat
    # scaffold is visible. Bound the additional non-bonded comparisons.
    if len(atoms) > 64:
        ordered = sorted(indices, key=points.__getitem__)
        sample = sorted(ordered[i * (len(ordered) - 1) // 63] for i in range(64))
        neighbors = {(min(b.a, b.b), max(b.a, b.b)) for b in bonds}
        neighbors.update(combinations(sample, 2))
        pair_indices = sorted(neighbors)
    else:
        pair_indices = combinations(indices, 2)
    pairs = []
    for i, j in pair_indices:
        x, y, z = points[i]
        other_x, other_y, other_z = points[j]
        dx, dy, dz = x - other_x, y - other_y, z - other_z
        length2 = dx * dx + dy * dy + dz * dz
        if length2 > 1e-20:
            heavy = atoms[i].element != "H" and atoms[j].element != "H"
            clearance2 = min(length2, .95**2 if heavy else .72**2)
            pairs.append((dx, dy, dz, length2, clearance2, 2. if heavy else 1.))
    return pairs


def _overlap_cost(pairs, direction):
    """Penalize nearly superimposed nuclei, giving the heavy-atom skeleton priority."""
    nx, ny, nz = direction
    cost = 0.
    for dx, dy, dz, length2, clearance2, weight in pairs:
        depth = dx * nx + dy * ny + dz * nz
        projected2 = length2 - depth * depth
        if projected2 >= clearance2:
            continue
        # Keep the squared distance nonnegative after floating-point roundoff.
        cost += weight * (1. - max(0., projected2) / clearance2)**2
    return cost


@lru_cache(maxsize=8)
def molecular_view(atoms, bonds=(), *, frame=CARTESIAN_AXES):
    """Choose an axis or octant bisector in the displayed coordinate frame."""
    if len(atoms) < 2:
        return CARTESIAN_AXES
    origin = atoms[0]
    points = [in_frame(frame, atom.x - origin.x, atom.y - origin.y, atom.z - origin.z) for atom in atoms]
    pairs = _visibility_pairs(atoms, bonds, points)
    return min(_STANDARD_VIEWS, key=lambda view: round(_overlap_cost(pairs, view[2]), 10))
