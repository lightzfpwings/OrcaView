"""Join ORCA NEB logs to the specific bands recorded in their XYZ files."""

from collections import Counter
from dataclasses import replace
from math import isclose
import re
from typing import NamedTuple

from orcaview.core.provenance import ArtifactRef
from orcaview.io.babel_structure import XYZFrame, read_xyz_frames
from ._native_output import _NUMBER, _finite
from .neb import neb_iteration_logs, parse_neb_paths


_COMMENT = re.compile(rf"Coordinates from ORCA-job (.+?)(?: NEB Path Image (\d+))?\s+E\s+({_NUMBER})")
_BAND_FILES = ("_MEP_trj.xyz", "_MEP.allxyz", "_MEP_zoom.allxyz")
_HISTORY_FILE = "_MEP_ALL_trj.xyz"
_ITERATION_LOG_SUFFIX = ".neb.log"


class _Trajectory(NamedTuple):
    source: ArtifactRef
    frames: tuple[XYZFrame, ...]
    energies: tuple[float, ...]


def _read_sibling(log, name):
    file = log.with_name(name)
    if file.is_symlink() or not file.is_file():
        raise ValueError("NEB companion must be a regular file in the log directory")
    return file, file.read_bytes()


def _read_trajectory(log, name):
    try:
        file, raw = _read_sibling(log, name)
        allxyz = file.suffix.lower() == ".allxyz"
        frames = read_xyz_frames(raw, file.stem, separator=">" if allxyz else None)
        owner = file.stem.removesuffix("_trj")
        # The final refined TS XYZ uses the primary job name in its comment.
        owners = (owner, owner.removesuffix("_NEB-TS_converged"))
        energies = []
        elements = tuple(atom.element for atom in frames[0].record.molecule.atoms)
        for index, frame in enumerate(frames, 1):
            match = _COMMENT.fullmatch(frame.comment.strip())
            if (not match or match[1] not in owners or (allxyz and match[2] != str(index))
                    or tuple(atom.element for atom in frame.record.molecule.atoms) != elements):
                return None
            energies.append(_finite(match[3]))
    except (OSError, ValueError, ArithmeticError):
        return None
    artifact = ArtifactRef.from_bytes(raw, "orca-neb-trajectory", str(file))
    return _Trajectory(artifact, frames, tuple(energies))


def _fill(path, trajectory, points, start, count, tolerance):
    if not trajectory or not points:
        return path
    artifact, frames, energies = trajectory
    if count != len(points) or start + count > len(frames):
        return path
    received = zip(points, frames[start:start + count], energies[start:start + count])
    known_atoms = next((point.atoms for point in path.points if point.atoms), ())
    elements = tuple(atom.element for atom in known_atoms)
    for point, frame, energy in received:
        if not isclose(energy, point.energy, rel_tol=0., abs_tol=tolerance):
            return path
        if elements and elements != tuple(atom.element for atom in frame.record.molecule.atoms):
            return path
        # ORCA prints the CI in the MEP coordinate system. Fixed endpoint
        # blocks may retain a different rigid orientation from the trajectory.
        if point.is_climbing_image and point.atoms:
            for logged, xyz in zip(point.atoms, frame.record.molecule.atoms):
                if any(abs(a - b) > 2e-6 for a, b in zip((logged.x, logged.y, logged.z), (xyz.x, xyz.y, xyz.z))):
                    return path
    attached = {point.image: replace(point, atoms=frames[index].record.molecule.atoms,
                                     trajectory_frame=index + 1, trajectory_source=artifact)
                for index, point in enumerate(points, start) if not point.atoms}
    return replace(path, points=tuple(attached.get(point.image, point) for point in path.points)) if attached else path


def _load_iteration_log(log, name, job):
    try:
        file, raw = _read_sibling(log, name)
        paths = parse_neb_paths(raw.decode("utf-8-sig").splitlines(), job=job)
    except (OSError, ValueError, ArithmeticError):
        return ()
    source = ArtifactRef.from_bytes(raw, "orca-neb-log", str(file))
    return tuple(replace(path, iteration_source=source) for path in paths if path.iteration is not None)


def attach_neb_trajectories(log, paths, lines):
    """Keep final summaries and logged band iterations distinct, even if a file has both."""
    direct_history = bool(paths) and all(path.iteration is not None for path in paths)
    log_names = Counter(path.iteration_log.casefold() for path in paths if path.iteration_log)
    if direct_history:
        groups = [(None, paths, log.name)]
    else:
        groups = [(path, _load_iteration_log(log, path.iteration_log, path.job)
                   if path.iteration_log and log_names[path.iteration_log.casefold()] == 1 else (), path.iteration_log)
                  for path in paths]
        if not groups:
            names = neb_iteration_logs(lines)
            if len(names) == 1:
                groups = [(None, _load_iteration_log(log, names[0], ""), names[0])]

    cache = {}

    def trajectory(name):
        if name not in cache:
            cache[name] = _read_trajectory(log, name)
        return cache[name]

    result = []
    filename_counts = Counter(name.casefold() for path in paths for name in path.trajectory_names)
    for final, iterations, name in groups:
        base = (name[:-len(_ITERATION_LOG_SUFFIX)] if name and name.lower().endswith(_ITERATION_LOG_SUFFIX)
                else log.stem)
        named = final.trajectory_names if final is not None else ()
        suffixes = (*_BAND_FILES, _HISTORY_FILE, "_NEB-TS_converged.xyz", "_NEB-CI_converged.xyz")
        files = {}
        for suffix in suffixes:
            names = [file for file in named if file.lower().endswith(suffix.lower())]
            if not names and (name is not None or len(paths) <= 1):
                names = [base + suffix]
            if len(names) == 1 and filename_counts[names[0].casefold()] <= 1:
                files[suffix] = names[0]

        history = trajectory(files[_HISTORY_FILE]) if iterations and _HISTORY_FILE in files else None
        total_images = sum(len(path.points) for path in iterations)
        if history and len(history.frames) != total_images:
            # Without index annotations a different number of images is ambiguous.
            history = None
        cursor = 0
        for index, iteration in enumerate(iterations):
            count = len(iteration.points)
            # The dedicated .NEB.log prints eight decimal places in Eh.
            iteration = _fill(iteration, history, iteration.points, cursor, count, 5.1e-9)
            cursor += count
            if index == len(iterations) - 1:
                for suffix in _BAND_FILES:
                    if suffix in files and any(not point.atoms for point in iteration.points):
                        candidate = trajectory(files[suffix])
                        if candidate and len(candidate.frames) == count:
                            iteration = _fill(iteration, candidate, iteration.points, 0, count, 5.1e-9)
            result.append(iteration)

        if final is None:
            continue
        for suffix in _BAND_FILES:
            band = tuple(point for point in final.points if point.image is not None)
            if suffix in files and final.complete and any(not point.atoms for point in band):
                candidate = trajectory(files[suffix])
                if candidate and len(candidate.frames) == len(band):
                    final = _fill(final, candidate, band, 0, len(band), 5.1e-6)
        for suffix, selected in (("_NEB-TS_converged.xyz", lambda p: p.image is None),
                                 ("_NEB-CI_converged.xyz", lambda p: p.is_climbing_image)):
            points = tuple(point for point in final.points if not point.atoms and selected(point))
            if points and suffix in files:
                candidate = trajectory(files[suffix])
                if candidate and len(candidate.frames) == 1:
                    final = _fill(final, candidate, points, 0, 1, 5.1e-6)
        result.append(final)
    return tuple(result)
