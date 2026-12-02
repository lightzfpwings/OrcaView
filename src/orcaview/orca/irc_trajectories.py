"""Associate ORCA's sibling XYZ trajectories with the accepted IRC log points."""

from collections import Counter
from dataclasses import replace
from math import isclose
import re

from orcaview.core.provenance import ArtifactRef
from orcaview.io.babel_structure import read_xyz_frames
from ._output_geometry import _NUMBER, _finite
from .irc import _IRC_ENERGY_TOLERANCE


IRC_TRAJECTORY_SUFFIXES = {"full": "_IRC_Full_trj.xyz", "forward": "_IRC_F_trj.xyz",
                           "backward": "_IRC_B_trj.xyz", "downhill": "_IRC_D_trj.xyz"}
_XYZ_COMMENT = re.compile(rf"Coordinates from ORCA-job (.+?)(?:\s+E\s+({_NUMBER}))?", re.I)


def _order(path, direction):
    if direction == "full":
        return path.points if path.complete else ()
    origin = next((point for point in path.points if point.coordinate == 0), None)
    downhill = origin is not None and not origin.is_transition_state
    if direction == "downhill":
        return path.points if downhill else ()
    if downhill:
        return ()
    if direction == "backward":
        return tuple(point for point in reversed(path.points) if point.coordinate < 0)
    return tuple(point for point in path.points if point.coordinate > 0)


def _match_frames(file, points, direction, *, complete, named, reference_atoms):
    first = {"forward": 1, "backward": -1, "downhill": 0}.get(direction, points[0].coordinate)
    step = -1 if direction == "backward" else 1
    if any(point.coordinate != first + index * step for index, point in enumerate(points)):
        return ()
    try:
        if file.is_symlink() or not file.is_file():
            return ()
        raw = file.read_bytes()
        frames = read_xyz_frames(raw, file.stem)
        if complete and len(frames) != len(points):
            return ()
        owner = file.stem.removesuffix("_trj")
        elements = tuple(atom.element for atom in (reference_atoms or frames[0].record.molecule.atoms))
        checked = []
        for point, frame in zip(points, frames):
            atoms = frame.record.molecule.atoms
            comment = _XYZ_COMMENT.fullmatch(frame.comment.strip())
            if (not comment or comment[1] != owner
                    or elements != tuple(atom.element for atom in atoms)):
                return ()
            if comment[2] is not None:
                if not isclose(_finite(comment[2]), point.energy, rel_tol=0.0, abs_tol=_IRC_ENERGY_TOLERANCE):
                    return ()
            elif not (complete and named and reference_atoms):
                # Older ORCA XYZ comments omit energies. Require a finalized
                # path, the printed filename, atom order and an exact frame count.
                return ()
            if point.atoms and any(abs(a - b) > 2e-6 for logged, xyz in zip(point.atoms, atoms)
                                   for a, b in zip((logged.x, logged.y, logged.z), (xyz.x, xyz.y, xyz.z))):
                return ()
            checked.append((point, atoms))
    except (OSError, ValueError, ArithmeticError):
        return ()
    source = ArtifactRef.from_bytes(raw, "orca-irc-trajectory", str(file))
    return tuple(replace(point, atoms=atoms, trajectory_source=source, trajectory_frame=index)
                 for index, (point, atoms) in enumerate(checked, 1) if not point.atoms)


def attach_irc_trajectories(log, paths):
    """Fill missing coordinates from named sibling files without changing the log energies."""
    name_counts = Counter(name.casefold() for path in paths for name in path.trajectory_names)
    results = []
    for path in paths:
        attached = {}
        reference_atoms = next((point.atoms for point in path.points if point.atoms), ())
        for direction, suffix in IRC_TRAJECTORY_SUFFIXES.items():
            points = _order(path, direction)
            if not any(not point.atoms and point.coordinate not in attached for point in points):
                continue
            names = [name for name in path.trajectory_names if name.lower().endswith(suffix.lower())]
            if not names and len(paths) == 1:
                names = [log.stem + suffix]
            if len(names) == 1:
                name = names[0]
                if name_counts[name.casefold()] > 1:
                    continue
                matches = _match_frames(log.with_name(name), points, direction, complete=path.complete,
                                        named=name in path.trajectory_names, reference_atoms=reference_atoms)
                for point in matches:
                    attached.setdefault(point.coordinate, point)
        results.append(replace(path, points=tuple(attached.get(point.coordinate, point) for point in path.points))
                       if attached else path)
    return tuple(results)
