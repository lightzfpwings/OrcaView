"""Molecular electrostatic potential of point nuclei and a Gaussian AO density.

The electronic term integrates the full density against 1/|r-C| using
McMurchie–Davidson Hermite Gaussian products and Boys functions, in atomic units.
"""

from collections import defaultdict
from functools import lru_cache
from itertools import product
import math

import numpy as np

from orcaview.core.elements import ATOMIC_NUMBERS
from orcaview.core.units import BOHR_IN_ANGSTROM
from orcaview.results.orbital_analysis import _angular_matrix
from orcaview.results.orbital_surface import _check_cancel
from orcaview.results.wavefunction_density import OccupiedSpace


@lru_cache(maxsize=12)
def _boys_table(order):
    # Taylor derivatives of F_n(T) are (-1)^k F_(n+k)(T).
    nodes, weights = np.polynomial.legendre.leggauss(56)
    u = (nodes + 1) / 2
    grid = np.arange(513) / 8
    integrand = np.exp(-grid[:, None] * u**2) * (.5 * weights)
    return np.column_stack([integrand @ (u**(2*(order+k))) / math.factorial(k) for k in range(7)])


def _boys(order, t):
    bounded = np.minimum(t, 64.)
    index = np.rint(bounded * 8).astype(int)
    delta = index / 8 - bounded
    table = _boys_table(order)
    value = table[index, -1]
    for k in range(5, -1, -1):
        value = value * delta + table[index, k]
    # At T > 64 the omitted upper incomplete gamma tail is below double
    # precision for the angular momenta supported by the Molden reader.
    far = t > 64
    value[far] = .5 * math.gamma(order + .5) * t[far] ** (-order - .5)
    values = [None] * (order+1)
    values[order] = value
    exponential = np.exp(-t)
    for n in range(order, 0, -1):
        values[n-1] = (2*t*values[n] + exponential) / (2*n-1)
    return values


def _shifted_polynomial(powers_a, powers_b, displacement, density):
    # Express both angular polynomials in Cartesian powers about center A.
    b_expansions = []
    for powers in powers_b.T:
        axes = []
        for degree, shift in zip(powers, displacement):
            axes.append([(i, math.comb(degree, i)*shift**(degree-i))
                         for i in range(degree+1) if i == degree or shift != 0])
        b_expansions.append([(np.array([x, y, z]), fx*fy*fz)
                             for (x, fx), (y, fy), (z, fz) in product(*axes)])
    shape = tuple(powers_a.max(axis=1) + powers_b.max(axis=1) + 1)
    polynomial = np.zeros(shape)
    for i, j in zip(*density.nonzero()):
        for powers, weight in b_expansions[j]:
            polynomial[tuple(powers_a[:, i] + powers)] += density[i, j] * weight
    return polynomial


def _hermite_axis(count, offset, inv_root):
    # (r-A)^a exp(-p(r-P)^2) in derivatives with respect to sqrt(p)*P.
    h = np.zeros((len(offset), count, count))
    h[:, 0, 0] = 1.
    for i in range(1, count):
        previous = h[:, i-1]
        h[:, i] = offset[:, None] * previous
        h[:, i, 1:] += .5 * inv_root[:, None] * previous[:, :-1]
        h[:, i, :-1] += inv_root[:, None] * np.arange(1, count) * previous[:, 1:]
    return h


def _shell_products(a, b, block, cancel):
    pa, ta = _angular_matrix(a.functions)
    pb, tb = _angular_matrix(b.functions)
    original_a, original_b = np.asarray(a.center), np.asarray(b.center)
    difference = original_b - original_a
    polynomial = _shifted_polynomial(pa, pb, -difference, ta.T @ block @ tb)
    aa, wa = np.array(a.primitives).T
    bb, wb = np.array(b.primitives).T
    exponent = (aa[:, None] + bb).ravel()
    offset = (np.broadcast_to(bb, (len(aa), len(bb))).ravel()/exponent)[:, None] * difference
    center = original_a + offset
    prefactor = (wa[:, None]*wb).ravel() * (2*np.pi/exponent)
    prefactor *= np.exp(-(aa[:, None]*bb).ravel()/exponent * (difference @ difference))
    batch = max(1, 131072 // polynomial.size)
    for first in range(0, len(exponent), batch):
        _check_cancel(cancel)
        band = slice(first, first + batch)
        inv_root = 1/np.sqrt(exponent[band])
        x, y, z = [_hermite_axis(n, offset[band, i], inv_root) for i, n in enumerate(polynomial.shape)]
        expanded = np.einsum("abc,iat->itbc", polynomial, x)
        expanded = np.einsum("itbc,ibu->ituc", expanded, y)
        expanded = np.einsum("ituc,icv->ituv", expanded, z)
        expanded *= prefactor[band, None, None, None]
        yield from zip(exponent[band], center[band], expanded)


@lru_cache(maxsize=512)
def _coulomb_terms(powers):
    # Derivatives of F_0(|u|²). Contract Cartesian terms into F_n times
    # powers of u = sqrt(p)*(P-C), before evaluating any field points.
    axes = []
    for degree in powers:
        axes.append([(degree-2*k, math.factorial(degree) //
                      (2**k * math.factorial(k) * math.factorial(degree-2*k)))
                     for k in range(degree//2 + 1)])
    terms = []
    for (x, a), (y, b), (z, c) in product(*axes):
        n = (sum(powers)+x+y+z)//2
        terms.append(((n, x, y, z), (-2)**n*a*b*c))
    return terms


def _density_products(wave, density, cancel):
    merged = {}
    start = np.cumsum([0] + [len(s.functions) for s in wave.shells])
    for i, left in enumerate(wave.shells):
        for j in range(i+1):
            _check_cancel(cancel)
            right = wave.shells[j]
            block = density[start[i]:start[i+1], start[j]:start[j+1]]
            if not block.any():
                continue
            for p, center, coefficients in _shell_products(left, right, block if i == j else 2*block, cancel):
                key = (p, *center)
                if key not in merged:
                    merged[key] = defaultdict(float)
                moments = merged[key]
                for powers in zip(*coefficients.nonzero()):
                    moments[powers] += coefficients[powers]
    groups = defaultdict(list)
    for key, moments in merged.items():
        _check_cancel(cancel)
        terms = defaultdict(float)
        for powers, value in moments.items():
            if value:
                for term, multiplier in _coulomb_terms(powers):
                    terms[term] += value * multiplier
        terms = {term: value for term, value in terms.items() if value}
        if terms:
            groups[max(term[0] for term in terms)].append((key, terms))
    return [_ProductGroup(order, members) for order, members in groups.items()]


class _ProductGroup:
    def __init__(self, order, members):
        self.order = order
        parameters = np.asarray([key for key, _ in members])
        self.centers = parameters[:, 1:]
        self.roots = np.sqrt(parameters[:, 0])
        all_terms = sorted(set().union(*(terms.keys() for _, terms in members)))
        self.terms = [(key, np.array([terms.get(key, 0.) for _, terms in members])) for key in all_terms]

    def accumulate(self, points, result, cancel):
        # Bound the primitive × point arrays also for large contractions.
        batch = max(1, 18000 // max(1, len(points)))
        for begin in range(0, len(self.roots), batch):
            _check_cancel(cancel)
            band = slice(begin, begin+batch)
            xyz = (self.centers[band, None, :] - points) * self.roots[band, None, None]
            x, y, z = xyz.transpose(2, 0, 1)
            t = x*x + y*y + z*z
            boys = _boys(self.order, t)
            powers = []
            for axis in (x, y, z):
                lookup = [1., axis]
                for _ in range(2, self.order+1):
                    lookup.append(lookup[-1] * axis)
                powers.append(lookup)
            px, py, pz = powers
            for (n, a, b, c), weights in self.terms:
                part = weights[band]
                if part.any():
                    result -= part @ (boys[n] * px[a] * py[b] * pz[c])


class ElectrostaticPotential:
    def __init__(self, wave, cancel=None, *, space=None):
        _check_cancel(cancel)
        if wave.core_electrons is None:
            raise ValueError("Electrostatic potential requires known effective nuclear charges.")
        space = space if space is not None else OccupiedSpace(wave)
        space.require_field("esp")
        density = (space.coefficients * space.total) @ space.coefficients.T
        self.products = _density_products(wave, density, cancel)
        self.nuclei = np.array([(a.x, a.y, a.z) for a in wave.molecule.atoms]) / BOHR_IN_ANGSTROM
        core = wave.core_electrons or (0,) * len(self.nuclei)
        self.charges = np.array([ATOMIC_NUMBERS[a.element]-n for a, n in zip(wave.molecule.atoms, core)])

    def values(self, points, cancel=None):
        """Potential energy per positive unit charge in Eh/e, at positions in bohr."""
        points = np.asarray(points, dtype=float)
        if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
            raise ValueError("Field coordinates must be finite Cartesian triples in bohr.")
        result = np.zeros(len(points))
        for first in range(0, len(points), 512):
            _check_cancel(cancel)
            part = slice(first, first+512)
            coords = points[part]
            for z, center in zip(self.charges, self.nuclei):
                if z:
                    r = np.linalg.norm(coords-center, axis=1)
                    if np.any(r == 0):
                        raise ValueError("Electrostatic potential diverges at a point nucleus.")
                    result[part] += z/r
            for group in self.products:
                group.accumulate(coords, result[part], cancel)
        return result
