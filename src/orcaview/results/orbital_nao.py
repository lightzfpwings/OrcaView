"""Natural atomic orbital projections for spherical AOs (Reed, Weinstock & Weinhold)."""

from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from orcaview.core.elements import ATOMIC_NUMBERS
from orcaview.results.orbital_surface import _check_cancel


@lru_cache(maxsize=1)
def atomic_reference():
    path = Path(__file__).with_name("data") / "atomic_partitions.json"
    return json.loads(path.read_text(encoding="ascii"))


def _powers(metric):
    e, u = np.linalg.eigh(metric)
    if e[0] <= 1e-12*e[-1] or e[-1] <= 0:
        raise ValueError("The AO basis is linearly dependent for NAO decomposition.")
    root = np.sqrt(e)
    return (u*root) @ u.T, (u/root) @ u.T


def _core_count(z, removed):
    if 57 <= z < 71 and 47 <= removed <= 58:
        return "4s3p2d1f"
    if 89 <= z < 103 and 79 <= removed <= 90:
        return "5s4p3d2f"
    config = atomic_reference()["ecp_core"].get(str(removed))
    if config is None:
        raise ValueError("The ECP core configuration is unavailable for NAO decomposition.")
    return config


def nao_projection(wave, s, density, cancel=None):
    # Preserve the PySCF-style decomposition used for individual MO percentages.
    coefficients, _ = nao_basis(wave, s, density, cancel, refine_rydberg=False)
    return coefficients.T @ s


def _radial_natural(ids, metric, density):
    radial = []
    for matrix in (metric, density):
        shell_blocks = matrix[ids[:, None, :, None], ids[None, :, None, :]]
        radial.append(shell_blocks.trace(axis1=2, axis2=3) / ids.shape[1])
    _, inv = _powers(radial[0])
    eig, vec = np.linalg.eigh(inv @ radial[1] @ inv)
    return eig[::-1], inv @ vec[:, ::-1]


def _orthogonalize(block, s, weights=None):
    root, inv = _powers(block.T @ s @ block)
    if weights is not None:
        u, _, vt = np.linalg.svd(root * weights, full_matrices=False)
        inv = inv @ (u @ vt)
    return block @ inv


def _rydberg_basis(block, indices, shell_ids, s, covariant, cancel):
    # Schmidt projection changes both the Rydberg metric and occupations.
    # Re-naturalize radial blocks before weighting these remaining functions.
    metric = block.T @ s @ block
    density = block.T @ covariant @ block
    offset = {ao: i for i, ao in enumerate(indices)}
    weights = np.empty(len(indices))
    for shells in shell_ids.values():
        _check_cancel(cancel)
        ids = np.array([[offset[k] for k in row] for row in shells if row[0] in offset])
        if not len(ids):
            continue
        occ, transform = _radial_natural(ids, metric, density)
        for m in ids.T:
            block[:, m] = block[:, m] @ transform
            weights[m] = occ
    significant = weights > 1e-4
    result = np.empty_like(block)
    if significant.any():
        result[:, significant] = _orthogonalize(block[:, significant], s, weights[significant])
    if not significant.all():
        occupied = result[:, significant]
        rest = block[:, ~significant]
        rest -= occupied @ (occupied.T @ s @ rest)
        result[:, ~significant] = _orthogonalize(rest, s)
    return result


def nao_basis(wave, s, density, cancel=None, *, refine_rydberg=True):
    """Return S-orthonormal AO coefficients and the indices of explicit core NAOs."""
    if wave.core_electrons is None:
        raise ValueError("NAO decomposition requires known effective nuclear charges.")
    shell_ids = defaultdict(list)
    offset = 0
    for shell in wave.shells:
        size = len(shell.functions)
        if size != 2*shell.angular+1:
            raise ValueError("NAO decomposition requires spherical d and higher shells.")
        shell_ids[shell.atom_index, shell.angular].append(np.arange(offset, offset+size))
        offset += size
    covariant = s @ density @ s
    pre = np.zeros_like(s)
    occupations = np.zeros(len(s))
    groups = [[], [], []]  # core, valence, Rydberg
    reference = atomic_reference()["core_valence_shells"]
    for (atom, l), shells in shell_ids.items():
        _check_cancel(cancel)
        ids = np.array(shells)
        occ, transform = _radial_natural(ids, s, covariant)
        for m in ids.T:
            pre[np.ix_(m, m)] = transform
        z = ATOMIC_NUMBERS[wave.molecule.atoms[atom].element]
        if z >= len(reference):
            raise ValueError("The atomic valence configuration is unavailable for NAO decomposition.")
        removed = _core_count(z, wave.core_electrons[atom] if wave.core_electrons else 0)
        core, valence = reference[z]
        for n, row in enumerate(ids):
            occupations[row] = occ[n]
            rank = n + (int(removed[2*l]) if l < 4 else 0)
            group = 2
            if l < 4 and rank < int(core[2*l]):
                group = 0
            elif l < 4 and rank < int(valence[2*l]) and occ[n] > 1e-10:
                group = 1
            groups[group].extend(row)
    # Orthogonalize core, then occupancy-weighted valence, then the residual space.
    # A final intra-atom, intra-l rotation leaves all reported group sums invariant.
    orbitals = np.zeros_like(s)
    earlier = []
    for group, indices in enumerate(groups):
        _check_cancel(cancel)
        if not indices:
            continue
        block = pre[:, indices]
        if earlier:
            q = orbitals[:, earlier]
            block -= q @ (q.T @ s @ block)
        if refine_rydberg and group == 2:
            orbitals[:, indices] = _rydberg_basis(block, indices, shell_ids, s, covariant, cancel)
        else:
            orbitals[:, indices] = _orthogonalize(block, s, occupations[indices] if group == 1 else None)
        earlier.extend(indices)
    projection = orbitals.T @ s
    if not np.allclose(projection @ orbitals, np.eye(len(s)), atol=2e-6, rtol=0):
        raise ValueError("The natural atomic orbitals could not be orthonormalized.")
    return orbitals, tuple(groups[0])
