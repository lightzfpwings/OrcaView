"""Independent one- and two-center NBO search in an occupancy-weighted NAO basis."""

from array import array
from dataclasses import dataclass, replace
from itertools import combinations

import numpy as np

from orcaview.io.molden_orbitals import MolecularOrbital, MoldenOrbitals
from orcaview.results.orbital_analysis import OrbitalAnalysis
from orcaview.results.orbital_nao import nao_basis
from orcaview.results.orbital_surface import _check_cancel
from orcaview.results.wavefunction_density import OccupiedSpace


@dataclass(frozen=True)
class BondOrbital:
    number: int
    channel: str
    kind: str
    atoms: tuple
    occupancy: float
    polarization: tuple  # squared NHO coefficients, corresponding to atoms


@dataclass(frozen=True)
class Interaction:
    donor: int
    acceptor: int
    channel: str
    energy_kcal_mol: float
    gap_hartree: float
    coupling_hartree: float


@dataclass
class BondAnalysis:
    orbitals: list
    interactions: list
    wave: MoldenOrbitals
    lewis_electrons: float
    total_electrons: float
    threshold_fraction: float
    has_fock: bool

    def report(self):
        from dataclasses import asdict
        return dict(method="OrcaView one- and two-center NBO", molecule=self.wave.molecule.name,
                    elements=[atom.element for atom in self.wave.molecule.atoms],
                    threshold_fraction=self.threshold_fraction,
                    lewis_electrons=self.lewis_electrons, total_electrons=self.total_electrons,
                    non_lewis_electrons=self.total_electrons-self.lewis_electrons,
                    has_canonical_fock=self.has_fock, minimum_e2_kcal_mol=.5,
                    orbitals=[asdict(o) for o in self.orbitals],
                    interactions=[asdict(i) for i in self.interactions])


def _eigen(matrix):
    values, vectors = np.linalg.eigh(matrix)
    return values[::-1], vectors[:, ::-1]


def _channel_basis(density, owner, core, threshold, cancel):
    """Build each NHO on its own atom and rediagonalize each accepted bond pair."""
    size = len(owner)
    rows = []
    vectors = []
    centers = [np.flatnonzero(owner == i) for i in range(int(owner.max()) + 1)]
    free = []
    local_occupations = []
    core_mask = np.zeros(size, dtype=bool)
    core_mask[list(core)] = True

    def append(kind, atoms, blocks):
        vec = np.zeros(size)
        for atom, block in zip(atoms, blocks):
            vec[centers[atom]] = block
        vectors.append(vec)
        rows.append((kind, tuple(i + 1 for i in atoms), tuple(float(b @ b) for b in blocks)))

    for atom, ids in enumerate(centers):
        _check_cancel(cancel)
        local_density = density[np.ix_(ids, ids)]
        local = np.eye(len(ids))
        core_axes = local[:, core_mask[ids]]
        if core_axes.shape[1]:
            core_occ, rotation = _eigen(core_axes.T @ local_density @ core_axes)
            for weight, vec in zip(core_occ, (core_axes @ rotation).T):
                append("CR" if weight >= threshold else "Residual", (atom,), (vec,))
        axes = local[:, ~core_mask[ids]]
        occ, rotation = _eigen(axes.T @ local_density @ axes)
        hybrids = axes @ rotation
        for vec in hybrids[:, occ >= threshold].T:
            append("LP", (atom,), (vec,))
        free.append(hybrids[:, occ < threshold])
        local_occupations.append(occ[occ < threshold])

    # Rank candidates by pair occupancy. Conflicting hybrids on a common
    # center cannot both enter the same Lewis structure.
    candidates = []
    for a, b in combinations(range(len(centers)), 2):
        _check_cancel(cancel)
        qa, qb = free[a], free[b]
        if not qa.shape[1] or not qb.shape[1]:
            continue
        ia, ib = centers[a], centers[b]
        cross = qa.T @ density[np.ix_(ia, ib)] @ qb
        if np.max(np.abs(cross)) < 1e-12:
            continue
        da, db = local_occupations[a], local_occupations[b]
        if max(da[0], db[0]) + np.linalg.norm(cross) < threshold:
            continue
        occ, rotation = _eigen(np.block([[np.diag(da), cross], [cross.T, np.diag(db)]]))
        for weight, vec in zip(occ, rotation.T):
            if weight < threshold:
                break
            ha, hb = vec[:len(da)], vec[len(da):]
            na, nb = np.linalg.norm(ha), np.linalg.norm(hb)
            if min(na, nb) > 1e-7:
                candidates.append((float(weight), a, b, ha / na, hb / nb))

    chosen = [[] for _ in centers]
    bonds = []

    def fits(atom, hybrid):
        previous = chosen[atom]
        if len(previous) == len(hybrid):
            return False
        if not previous:
            return True
        old = np.column_stack([v for v, _ in previous])
        if np.max((old.T @ hybrid) ** 2) > .70:
            return False
        return np.linalg.norm(hybrid - old @ np.linalg.lstsq(old, hybrid, rcond=None)[0]) > 1e-6

    for weight, a, b, ha, hb in sorted(candidates, key=lambda item: -item[0]):
        _check_cancel(cancel)
        if fits(a, ha) and fits(b, hb):
            bonds.append((a, b, len(chosen[a]), len(chosen[b])))
            chosen[a].append((ha, weight))
            chosen[b].append((hb, weight))

    nhos = []
    residuals = []
    for atom, selected in enumerate(chosen):
        _check_cancel(cancel)
        axes = free[atom]
        if selected:
            weighted = np.column_stack([vec * occ for vec, occ in selected])
            u, _, vt = np.linalg.svd(weighted, full_matrices=True)
            rank = len(selected)
            nhos.append(axes @ (u[:, :rank] @ vt))
            axes = axes @ u[:, rank:]
        else:
            nhos.append(None)
        ids = centers[atom]
        _, rotation = _eigen(axes.T @ density[np.ix_(ids, ids)] @ axes)
        residuals.append(axes @ rotation)

    for a, b, left, right in bonds:
        _check_cancel(cancel)
        ids = np.concatenate([centers[a], centers[b]])
        ha, hb = nhos[a][:, left], nhos[b][:, right]
        pair = np.zeros((len(ids), 2))
        pair[:len(ha), 0], pair[len(ha):, 1] = ha, hb
        _, rotation = _eigen(pair.T @ density[np.ix_(ids, ids)] @ pair)
        for kind, (ca, cb) in zip(("BD", "BD*"), rotation.T):
            append(kind, (a, b), (ca * ha, cb * hb))
    for atom, residual in enumerate(residuals):
        for vec in residual.T:
            append("Residual", (atom,), (vec,))
    transform = np.column_stack(vectors)
    if transform.shape != (size, size) or not np.allclose(transform.T @ transform, np.eye(size), atol=2e-7):
        raise ValueError("The natural bond orbitals could not be orthonormalized.")
    return rows, transform


def _interactions(rows, offset, capacity, fock, channel, cancel):
    result = []
    acceptors = np.array([i for i, row in enumerate(rows) if row[0] in ("BD*", "Residual")], dtype=int)
    energies = fock.diagonal()
    for i, row in enumerate(rows):
        _check_cancel(cancel)
        if row[0] not in ("LP", "CR", "BD"):
            continue
        virtual = acceptors[energies[acceptors] > energies[i] + 1e-8]
        gaps = energies[virtual] - energies[i]
        # Zeroth-order Lewis donor occupancy in the NBO perturbation expansion.
        strength = 627.509474 * capacity * fock[i, virtual] ** 2 / gaps
        for j, gap, e2 in zip(virtual, gaps, strength):
            if e2 >= .5:
                result.append(Interaction(offset+i+1, offset+int(j)+1, channel, float(e2),
                                          float(gap), float(abs(fock[i, j]))))
    return result


def natural_bonds(wave, threshold=.95, cancel=None):
    """A single Lewis search at a specified fraction of the channel's full occupancy."""
    if not .5 < threshold <= 1:
        raise ValueError("The bond occupancy fraction must be above 0.5 and at most 1.")
    space = OccupiedSpace(wave)
    alpha, beta = space.spin_weights()
    analysis = OrbitalAnalysis(wave)
    s = analysis.overlap(cancel)
    basis, core = nao_basis(wave, s, analysis.density, cancel)
    projected = basis.T @ s
    occupied = projected @ space.coefficients
    split = any(mo.spin == "Beta" for mo in wave.orbitals) or not np.array_equal(alpha, beta)
    channels = (("Alpha", alpha, 1), ("Beta", beta, 1)) if split else (("Total", space.total, 2),)
    records, mos, interactions = [], [], []
    lewis = total = 0.
    has_fock = wave.kind == "mo" and (not split or any(mo.spin == "Beta" for mo in wave.orbitals))
    for channel, weights, capacity in channels:
        _check_cancel(cancel)
        density = (occupied * weights) @ occupied.T
        if abs(np.trace(density) - weights.sum()) > 2e-4 * max(1, weights.sum()):
            raise ValueError("The AO overlap and supplied occupations give inconsistent electron counts.")
        meta, vectors = _channel_basis(density, analysis.atoms, core, threshold*capacity, cancel)
        counts = ((vectors.T @ occupied) ** 2) @ weights
        ao = basis @ vectors
        offset = len(records)
        for i, ((kind, atoms, polarization), occ) in enumerate(zip(meta, counts)):
            # Consistent display phase, also for eigensolvers returning either sign.
            col = ao[:, i]
            sign = -1 if col[np.argmax(np.abs(col))] < 0 else 1
            number = offset + i + 1
            records.append(BondOrbital(number, channel, kind, atoms, float(occ), polarization))
            mos.append(MolecularOrbital("Beta" if channel == "Beta" else "Alpha", i, None, float(occ),
                                        kind, array("d", sign * col)))
            total += occ
            if kind in ("CR", "LP", "BD"):
                lewis += occ
        if has_fock:
            canonical = [mo for mo in wave.orbitals if mo.spin == ("Beta" if channel == "Beta" else "Alpha")]
            c = np.array([mo.coefficients for mo in canonical])
            transform = c @ projected.T @ vectors
            if any(mo.energy is None for mo in canonical) or not np.allclose(
                    transform.T @ transform, np.eye(len(vectors)), atol=2e-5, rtol=0):
                has_fock = False
                interactions.clear()
            else:
                fock = (transform.T * [mo.energy for mo in canonical]) @ transform
                interactions.extend(_interactions(meta, offset, capacity, fock, channel, cancel))
    interactions.sort(key=lambda item: -item.energy_kcal_mol)
    return BondAnalysis(records, interactions, replace(wave, kind="localized", orbitals=tuple(mos)),
                        float(lewis), float(total), threshold, has_fock)
