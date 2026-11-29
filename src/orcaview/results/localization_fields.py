"""Electron and spin densities, ELF and LOL for real collinear Gaussian wavefunctions."""

import math

import numpy as np

from orcaview.core.units import BOHR_IN_ANGSTROM
from orcaview.core.volume_grid import VolumeGrid
from orcaview.io.cube import CubeData, CubeField
from orcaview.results.electrostatic import ElectrostaticPotential
from orcaview.results.field_catalog import FIELD_SPECS
from orcaview.results.orbital_surface import _check_cancel
from orcaview.results.wavefunction_density import OccupiedSpace


FIELDS = {key: spec.label for key, spec in FIELD_SPECS.items()}
VACUUM_DENSITY = 1e-10


def basis_values(shells, points, gradients=False, cancel=None):
    """Evaluate normalized AOs and optional Cartesian derivatives at points in bohr."""
    values, derivative, _ = _basis_derivatives(shells, points, gradients, False, cancel)
    return values, derivative


def _basis_derivatives(shells, points, gradients, laplacian, cancel):
    size = sum(len(shell.functions) for shell in shells)
    values = np.empty((len(points), size))
    derivative = np.empty((3, len(points), size)) if gradients else None
    lap = np.empty_like(values) if laplacian else None
    col = 0
    for shell in shells:
        _check_cancel(cancel)
        xyz = (points - shell.center).T
        r2 = np.einsum("ip,ip->p", xyz, xyz)
        radial = np.zeros(len(points))
        radial_deriv = np.zeros(len(points)) if gradients else None
        radial_second = np.zeros(len(points)) if laplacian else None
        for exponent, weight in shell.primitives:
            primitive = weight * np.exp(-exponent * r2)
            radial += primitive
            if gradients:
                radial_deriv -= 2 * exponent * primitive
            if laplacian:
                radial_second += 4 * exponent**2 * primitive
        powers = [[np.ones(len(points))] for _ in range(3)]
        for axis, coord in enumerate(xyz):
            for _ in range(shell.angular):
                powers[axis].append(powers[axis][-1] * coord)
        for terms in shell.functions:
            polynomial = np.zeros(len(points))
            dpoly = np.zeros_like(xyz) if gradients else None
            lpoly = np.zeros(len(points)) if laplacian else None
            for indices, factor in terms:
                monomial = factor * powers[0][indices[0]] * powers[1][indices[1]] * powers[2][indices[2]]
                polynomial += monomial
                if gradients:
                    for axis, degree in enumerate(indices):
                        if degree:
                            a, b = (axis + 1) % 3, (axis + 2) % 3
                            dpoly[axis] += (factor * degree * powers[axis][degree-1] *
                                            powers[a][indices[a]] * powers[b][indices[b]])
                            if laplacian and degree >= 2:
                                lpoly += (factor * degree * (degree-1) * powers[axis][degree-2] *
                                          powers[a][indices[a]] * powers[b][indices[b]])
            values[:, col] = radial * polynomial
            if gradients:
                derivative[:, :, col] = radial * dpoly + xyz * (polynomial * radial_deriv)
            if laplacian:
                # Each angular polynomial is homogeneous of degree l.
                lap[:, col] = radial*lpoly + polynomial*((2*shell.angular+3)*radial_deriv + r2*radial_second)
            col += 1
    return values, derivative, lap


def _evaluate(wave, space, points, field, cancel):
    gradients = field in ("elf", "lol", "density-gradient", "density-laplacian")
    basis, derivatives, lap = _basis_derivatives(wave.shells, points, gradients, field == "density-laplacian", cancel)
    psi = basis @ space.coefficients
    square = psi ** 2
    if field == "density":
        return square @ space.total
    if field == "charge-density":
        return -(square @ space.total)
    if field in ("alpha-density", "beta-density"):
        return square @ space.spin[0 if field == "alpha-density" else 1]
    if field == "spin-density":
        return square @ space.difference
    grad = derivatives @ space.coefficients
    if field == "density-gradient":
        return 2*np.linalg.norm(np.einsum("pi,api->ap", psi*space.total, grad), axis=0)
    grad2 = np.einsum("api,api->pi", grad, grad)
    if field == "density-laplacian":
        return 2*((grad2 + psi*(lap @ space.coefficients)) @ space.total)
    kinetic = .5 * (grad2 @ space.total)
    pauli = np.zeros(len(points))
    uniform = np.zeros(len(points))
    for weights in space.spin:
        rho = square @ weights
        uniform += .3 * (6 * np.pi ** 2) ** (2 / 3) * rho ** (5 / 3)
        if field == "elf":
            # For one real occupied orbital the Pauli excess vanishes identically.
            if np.count_nonzero(weights) <= 1:
                continue
            half_gradient = np.einsum("pi,api->ap", psi * weights, grad)
            norm2 = np.einsum("ap,ap->p", half_gradient, half_gradient)
            weizsaecker = np.divide(norm2, rho, out=np.zeros_like(rho), where=rho > 0)
            pauli += .5 * np.maximum(grad2 @ weights - weizsaecker, 0.)
    valid = square @ space.total >= VACUUM_DENSITY
    out = np.zeros(len(points))
    if field == "elf":
        out[valid] = 1 / (1 + (pauli[valid] / uniform[valid]) ** 2)
    else:
        out[valid] = uniform[valid] / (uniform[valid] + kinetic[valid])
    return out


def field_values(wave, points, field, cancel=None, *, space=None):
    """Return field values in atomic units at Cartesian coordinates supplied in bohr."""
    if field not in FIELDS:
        raise ValueError("Unknown real-space field.")
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError("Field coordinates must be finite Cartesian triples in bohr.")
    space = space if space is not None else OccupiedSpace(wave)
    space.require_field(field)
    if field == "esp":
        return ElectrostaticPotential(wave, cancel, space=space).values(points, cancel)
    chunk = max(1, min(2048, 180_000 // max(space.coefficients.shape)))
    result = np.empty(len(points))
    for first in range(0, len(points), chunk):
        part = slice(first, first + chunk)
        _check_cancel(cancel)
        result[part] = _evaluate(wave, space, points[part], field, cancel)
    return result


def _avoid_point_nuclei(atoms, origin, shape, spacing):
    # A point charge is singular at a nucleus. If one is on this lattice,
    # shift x into the widest gap between nuclear phases and retain both margins.
    phases = (atoms-origin)/spacing
    aligned = np.abs(phases - np.rint(phases)) <= 1e-9
    if aligned.all(axis=1).any():
        forbidden = np.sort((-phases[aligned[:, 1:].all(axis=1), 0]) % 1)
        ends = np.append(forbidden[1:], forbidden[0]+1)
        i = np.argmax(ends-forbidden)
        origin[0] -= ((forbidden[i]+ends[i])*.5 % 1)*spacing
        return (shape[0]+1, *shape[1:])
    return shape


def field_cube(wave, field, spacing=.20, padding=2., cancel=None):
    """Sample an atom-aligned bounding box. Both grid controls are in angstroms."""
    if field not in FIELDS or not all(math.isfinite(v) and v > 0 for v in (spacing, padding)):
        raise ValueError("Choose a field and positive finite grid spacing and padding.")
    space = OccupiedSpace(wave)
    space.require_field(field)
    atoms = np.array([(a.x, a.y, a.z) for a in wave.molecule.atoms])
    origin = atoms.min(axis=0) - padding
    extents = np.ptp(atoms, axis=0) + 2 * padding
    if not np.isfinite(extents).all() or any(extent >= 5_000_000 * spacing for extent in extents):
        raise ValueError("The grid exceeds five million points. Increase the spacing or reduce the padding.")
    shape = tuple(max(2, 1 + math.ceil(float(extent) / spacing)) for extent in extents)
    if field == "esp":
        shape = _avoid_point_nuclei(atoms, origin, shape, spacing)
    size = math.prod(shape)
    if size > 5_000_000:
        raise ValueError("The grid exceeds five million points. Increase the spacing or reduce the padding.")
    grid = VolumeGrid(shape, tuple(origin), tuple(map(tuple, np.eye(3) * spacing)))
    potential = ElectrostaticPotential(wave, cancel, space=space) if field == "esp" else None
    values = np.empty(size)
    for first in range(0, size, 8192):
        _check_cancel(cancel)
        last = min(size, first + 8192)
        indices = np.asarray(np.unravel_index(np.arange(first, last), shape)).T
        points = (origin + indices * spacing) / BOHR_IN_ANGSTROM
        values[first:last] = (potential.values(points, cancel) if potential is not None else
                              field_values(wave, points, field, cancel, space=space))
    data = CubeField(1, memoryview(values).toreadonly(), float(values.min()), float(values.max()))
    detail = FIELD_SPECS[field].unit.replace("³", "^3").replace("⁴", "^4").replace("⁵", "^5")
    if field in ("elf", "lol"):
        detail += "; zero below rho = 1e-10 e/bohr^3"
    return CubeData(wave.molecule, grid, (data,), ("OrcaView " + field, detail), "bohr")
