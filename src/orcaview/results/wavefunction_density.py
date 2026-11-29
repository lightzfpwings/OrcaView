"""Spin-resolved real orbital occupations and whole-molecule atomic populations."""

from dataclasses import dataclass
from typing import Optional

import numpy as np

from orcaview.core.elements import ATOMIC_NUMBERS
from orcaview.results.orbital_analysis import OrbitalAnalysis
from orcaview.results.orbital_nao import nao_basis
from orcaview.results.orbital_surface import _check_cancel


class OccupiedSpace:
    """Compact AO-to-occupied-MO transform, retaining the occupations as supplied."""

    def __init__(self, wave):
        if not (wave.complete_density or wave.complete_spin_density):
            raise ValueError("A complete electron-density wavefunction is required.")
        mos = [mo for mo in wave.orbitals if mo.occupation != 0]
        size = sum(len(s.functions) for s in wave.shells)
        self.coefficients = np.array([mo.coefficients for mo in mos]).reshape(-1, size).T
        weights = np.array([mo.occupation for mo in mos])
        self.spin = self.difference = None
        if wave.complete_spin_density:
            self.total = None
            self.difference = weights
            return
        unrestricted = any(mo.spin == "Beta" for mo in wave.orbitals)
        limit = 1 if unrestricted else 2
        if min(weights) < -1e-7 or max(weights) > limit + 1e-7:
            raise ValueError("The orbital occupations are outside the physical range.")
        self.total = np.clip(weights, 0, limit)
        if unrestricted:
            alpha = np.array([mo.spin == "Alpha" for mo in mos])
            self.spin = (self.total * alpha, self.total * ~alpha)
        elif np.all(np.abs(self.total - 2) < 1e-7):
            self.spin = (self.total / 2, self.total / 2)
        elif wave.kind in ("mo", "qro") and np.allclose(self.total, self.total.round(), rtol=0, atol=1e-7):
            # Restricted high-spin determinants use one alpha electron in each singly occupied MO.
            alpha = np.minimum(self.total, 1.)
            self.spin = (alpha, self.total - alpha)
        if self.spin is not None:
            self.difference = self.spin[0] - self.spin[1]

    def require_field(self, field):
        if self.total is None and field != "spin-density":
            raise ValueError("This spin-density orbital set contains only the spin difference.")
        if ((field == "spin-density" and self.difference is None) or
                (field in ("elf", "lol", "alpha-density", "beta-density") and self.spin is None)):
            self.spin_weights()

    def spin_weights(self):
        if self.spin is None:
            raise ValueError("Spin occupations are unavailable in this spatial orbital set. Open the canonical wavefunction.")
        return self.spin


@dataclass(frozen=True)
class AtomicPopulation:
    atom: int
    element: str
    electrons: Optional[float]
    charge: Optional[float]
    alpha: Optional[float]
    beta: Optional[float]
    spin: Optional[float]


def atomic_populations(wave, method="mulliken", cancel=None):
    space = OccupiedSpace(wave)
    analysis = OrbitalAnalysis(wave)
    c = space.coefficients
    s = analysis.overlap(cancel)
    _check_cancel(cancel)
    if method == "mulliken":
        contributions = c * (s @ c)
    elif method == "lowdin":
        roots, vectors = analysis.eigenbasis(cancel)
        contributions = (vectors @ (roots[:, None] * (vectors.T @ c))) ** 2
    elif method == "npa":
        if space.total is None:
            raise ValueError("Natural population analysis requires the total electron density.")
        basis, _ = nao_basis(wave, s, analysis.density, cancel)
        contributions = (basis.T @ s @ c) ** 2
    else:
        raise ValueError("Unknown atomic population method.")
    count = len(wave.molecule.atoms)

    def sum_atoms(weights):
        return np.bincount(analysis.atoms, weights=contributions @ weights, minlength=count)

    weights = space.difference if space.total is None else space.total
    measured = sum_atoms(weights)
    if abs(measured.sum() - weights.sum()) > 2e-4 * max(1, np.abs(weights).sum()):
        raise ValueError("The AO overlap and supplied occupations give inconsistent electron counts.")
    if space.total is None:
        return tuple(AtomicPopulation(i+1, atom.element, None, None, None, None, float(measured[i]))
                     for i, atom in enumerate(wave.molecule.atoms))
    total = measured
    spin = None if space.spin is None else [sum_atoms(weights) for weights in space.spin]
    rows = []
    for i, atom in enumerate(wave.molecule.atoms):
        core = wave.core_electrons
        charge = None if core is None else float(ATOMIC_NUMBERS[atom.element] - (core[i] if core else 0) - total[i])
        alpha, beta = (None, None) if spin is None else (float(spin[0][i]), float(spin[1][i]))
        rows.append(AtomicPopulation(i + 1, atom.element, float(total[i]), charge, alpha, beta,
                                     None if spin is None else alpha - beta))
    return tuple(rows)
