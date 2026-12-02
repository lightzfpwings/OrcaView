"""Recover coordinate frames omitted from an ORCA optimization output."""

from collections import Counter
from math import isclose
from pathlib import PureWindowsPath
import re

from orcaview.core.provenance import ArtifactRef
from orcaview.io.babel_structure import read_xyz_frames
from orcaview.results.optimization import optimization_runs
from ._output_geometry import _NUMBER, _finite
from .log_properties import OptimizationFrame
from .log_sections import job_sections


OPTIMIZATION_TRAJECTORY_SUFFIX = "_trj.xyz"
_INPUT_NAME = re.compile(r"NAME\s*=\s*(.+)", re.I)
_INPUT_RULE = re.compile(r"={3,}")
_INPUT_BASE = re.compile(r'\|\s*\d+>\s*%base\s+(?:"([^"]+)"|(\S+))(?:\s*#.*)?\s*', re.I)
_XYZ_COMMENT = re.compile(rf"Coordinates from ORCA-job (.+?)(?:\s+E\s+({_NUMBER}))?", re.I)


def _base_name(line):
    name = PureWindowsPath(line.strip('" ')).name
    return name if name and name not in (".", "..") and not re.search(r'[:/\\\x00-\x1f]', name) else ""


def _input_base(lines, start, end):
    """The ORCA input header can identify the trajectory when the log was renamed."""
    for index in range(start + 1, end - 2):
        if (lines[index].strip().casefold() != "input file"
                or not _INPUT_RULE.fullmatch(lines[index - 1].strip())
                or not _INPUT_RULE.fullmatch(lines[index + 1].strip())):
            continue
        match = _INPUT_NAME.fullmatch(lines[index + 2].strip())
        if match is None:
            continue
        default = PureWindowsPath(_base_name(match[1])).stem
        for line in lines[index + 3:end]:
            if not line.lstrip().startswith("|"):
                break
            if base := _INPUT_BASE.fullmatch(line.strip()):
                return _base_name(base[1] or base[2])
        return default
    return ""


def _matches(file, points, geometry, owners, *, named):
    steps = tuple(point.step for point in points if point.step is not None)
    if any(step != index for index, step in enumerate(steps, 1)):
        return ()
    try:
        if file.is_symlink() or not file.is_file():
            return ()
        raw = file.read_bytes()
        frames = read_xyz_frames(raw, file.stem)
        if points[-1].step is None and len(points) != len(frames):
            return ()
        reference = next((geometry[p.line].atoms for p in points if p.line in geometry), ())
        elements = tuple(atom.element for atom in (reference or frames[0].record.molecule.atoms))
        additions = []
        for index, (point, frame) in enumerate(zip(points, frames), 1):
            match = _XYZ_COMMENT.fullmatch(frame.comment.strip())
            atoms = frame.record.molecule.atoms
            if not match or match[1] not in owners or tuple(atom.element for atom in atoms) != elements:
                return ()
            if match[2] is not None:
                # Both the optimization energy and the XYZ comment are printed to 12 decimals.
                if not isclose(_finite(match[2]), point.energy, rel_tol=0.0, abs_tol=1e-11):
                    return ()
            elif not (reference and named and points[-1].step is None and len(points) == len(frames)):
                return ()
            if point.line in geometry:
                other = geometry[point.line].atoms
                if (tuple(atom.element for atom in other) != elements
                        or any(abs(a - b) > 2e-6 for left, right in zip(other, atoms)
                               for a, b in zip((left.x, left.y, left.z), (right.x, right.y, right.z)))):
                    return ()
            else:
                additions.append((point.line, index, atoms))
    except (OSError, ValueError, ArithmeticError):
        return ()
    if not additions:
        return ()
    source = ArtifactRef.from_bytes(raw, "orca-optimization-trajectory", str(file))
    return tuple(OptimizationFrame(line, None, atoms, source, index) for line, index, atoms in additions)


def attach_optimization_trajectories(log, lines, report, *, sections=None):
    """Fill missing cycle coordinates from an energy-matched sibling trajectory."""
    runs = optimization_runs(report)
    geometry = {frame.energy_line: frame for frame in report.optimization_frames}
    if not any(point.line not in geometry for run in runs for point in run.points):
        return report.optimization_frames
    if sections is None:
        sections = job_sections(lines)
    bases = []
    for run in runs:
        first = run.points[0].line - 1
        section = next((start for start, end in sections if start <= first < end), first)
        bases.append(_input_base(lines, section, first))
    counts = Counter(base.casefold() for base in bases)
    additions = []
    for run, base in zip(runs, bases):
        if not any(point.line not in geometry for point in run.points):
            continue
        names = (base,) if base and counts[base.casefold()] == 1 else ()
        if len(runs) == 1 and log.stem not in names:
            names += (log.stem,)
        for name in names:
            path = log.with_name(name + OPTIMIZATION_TRAJECTORY_SUFFIX)
            frames = _matches(path, run.points, geometry, {name, base} - {""}, named=name == base)
            if frames:
                additions.extend(frames)
                break
    if not additions:
        return report.optimization_frames
    return tuple(sorted((*report.optimization_frames, *additions), key=lambda frame: frame.energy_line))
