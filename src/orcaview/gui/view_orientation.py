"""Choose a right-handed camera for a structure without a proper rotation axis."""

from functools import lru_cache
from itertools import combinations
import math

from orcaview.core._vectors import cross, dot, unit
from orcaview.core.elements import ATOMIC_NUMBERS


CARTESIAN_AXES = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))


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
    return tuple(a * x + b * y + c * z for a, b, c in rows)


def orbit(x, y, z, yaw, pitch):
    x, z = x * math.cos(yaw) + z * math.sin(yaw), -x * math.sin(yaw) + z * math.cos(yaw)
    y, z = y * math.cos(pitch) - z * math.sin(pitch), y * math.sin(pitch) + z * math.cos(pitch)
    return x, y, z


ORBIT_RADIANS_PER_PIXEL = .012


def _tilt(first, second, angle):
    c, s = math.cos(angle), math.sin(angle)
    return tuple(c * a + s * b for a, b in zip(first, second))


def _visibility_pairs(atoms, bonds, points, frame):
    indices = range(len(atoms))
    # Keep every bond in large structures so a ligand above an otherwise flat
    # scaffold is visible. Bound the additional non-bonded comparisons.
    if len(atoms) > 64:
        ordered = sorted(indices, key=lambda i: tuple(dot(points[i], axis) for axis in frame))
        sample = sorted(ordered[i * (len(ordered) - 1) // 63] for i in range(64))
        neighbors = {(min(b.a, b.b), max(b.a, b.b)) for b in bonds}
        neighbors.update(combinations(sample, 2))
        pair_indices = sorted(neighbors)
    else:
        pair_indices = combinations(indices, 2)
    pairs = []
    for i, j in pair_indices:
        delta = tuple(a - b for a, b in zip(points[i], points[j]))
        length2 = dot(delta, delta)
        if length2 > 1e-20:
            heavy = atoms[i].element != "H" and atoms[j].element != "H"
            clearance2 = min(length2, .95**2 if heavy else .72**2)
            pairs.append((*delta, length2, clearance2, 2. if heavy else 1.))
    return pairs


def _overlap_cost(pairs, direction):
    """Penalize nearly superimposed nuclei, giving the heavy-atom skeleton priority."""
    nx, ny, nz = direction
    cost = 0.
    for dx, dy, dz, length2, clearance2, weight in pairs:
        depth = dx * nx + dy * ny + dz * nz
        projected2 = max(0., length2 - depth * depth)
        if projected2 < clearance2:
            cost += weight * (1. - projected2 / clearance2)**2
    return cost


@lru_cache(maxsize=8)
def molecular_view(atoms, bonds=()):
    """Return screen (right, up, toward viewer) unit vectors in input coordinates."""
    if len(atoms) < 2:
        return CARTESIAN_AXES
    weights = [.25 if a.element == "H" else 1. for a in atoms]
    total = sum(weights)
    center = tuple(math.fsum(w * getattr(a, axis) for w, a in zip(weights, atoms)) / total for axis in "xyz")
    points = [(a.x - center[0], a.y - center[1], a.z - center[2]) for a in atoms]
    # Two far-apart backbone atoms define the horizontal span. Break distance
    # ties by element and position so reordering the file gives the same view.
    backbone = [i for i, a in enumerate(atoms) if a.element != "H"]
    indices = range(len(atoms))
    if len(backbone) < 2:
        backbone = indices

    def farthest(rows, distance):
        return max(rows, key=lambda i: (round(distance(i), 10), ATOMIC_NUMBERS[atoms[i].element], points[i]))

    end = farthest(backbone, lambda i: math.hypot(*points[i]))
    other = farthest(backbone, lambda i: math.dist(points[i], points[end]))
    if points[end] == points[other]:
        other = farthest(indices, lambda i: math.dist(points[i], points[end]))
    span = tuple(a - b for a, b in zip(points[end], points[other]))
    if math.hypot(*span) < 1e-10:
        return CARTESIAN_AXES
    right = unit(span)
    transverse = [cross(right, p) for p in points]
    edge = farthest(indices, lambda i: math.hypot(*transverse[i]))
    if math.hypot(*transverse[edge]) < 1e-10:
        reference = min(CARTESIAN_AXES, key=lambda axis: abs(dot(axis, right)))
        normal = unit(cross(right, reference))
        return right, cross(normal, right), normal
    normal = unit(transverse[edge])
    up = cross(normal, right)
    # Around the long axis, fit the plane of greatest spread. Its normal is
    # exact for a planar molecule, including one stored edge-on in the file.
    lateral = [(dot(p, up), dot(p, normal)) for p in points]
    yy = math.fsum(w * y * y for w, (y, z) in zip(weights, lateral))
    zz = math.fsum(w * z * z for w, (y, z) in zip(weights, lateral))
    yz = math.fsum(w * y * z for w, (y, z) in zip(weights, lateral))
    if math.hypot(yy - zz, 2 * yz) > 1e-10 * (yy + zz):
        up = _tilt(up, normal, .5 * math.atan2(2 * yz, yy - zz))
        normal = cross(right, up)
    depths = [dot(p, normal) for p in points]
    best = (right, up, normal)
    if max(depths) - min(depths) <= .1:  # Å across the whole structure
        return best
    pairs = _visibility_pairs(atoms, bonds, points, best)
    best_cost = _overlap_cost(pairs, normal)
    if best_cost == 0.:
        return best
    for roll in (0, 22.5, -22.5, 45, -45, 67.5, -67.5, 90):
        vertical = _tilt(up, normal, math.radians(roll))
        broadside = cross(right, vertical)
        for tilt in (0, 25, -25):
            toward = _tilt(broadside, right, math.radians(tilt))
            # Prefer the broad face among directions with similar visibility.
            cost = _overlap_cost(pairs, toward) + .04 * (1. - dot(normal, toward)**2)
            if cost < best_cost - 1e-10:
                best_cost = cost
                best = (cross(vertical, toward), vertical, toward)
    return best
