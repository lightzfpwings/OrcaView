"""IRC energy paths and their printed geometry evidence in ORCA logs."""

from dataclasses import dataclass, replace
from math import isclose
import re
from typing import Optional

from ..core._validation import finite_number, integer, require_tuple
from ..core.models import Atom
from ..core.provenance import ArtifactRef
from ._output_geometry import _COORDINATE_HEADING, _DASHES, _NUMBER, _finite, cartesian_atoms
from ._output_rows import FINAL_ENERGY


_MODULE = "intrinsic reaction coordinate calculation"
_SUMMARY = "irc path summary"
_DIRECTION = re.compile(r"(forward|backward|downhill)\s+irc", re.I)
_SETTINGS_DIRECTION = re.compile(r"Direction\s+\.{3,}\s+(forward and backward|forward-only|backward-only|downhill)", re.I)
_ATOM_COUNT = re.compile(r"Nr\. of atoms\s+\.{3,}\s+([0-9]{1,9})", re.I)
_TABLE_HEADER = re.compile(r"(Step|Iteration)\s+E\(Eh\)\s+dE\(kcal/mol\)\s+max\(\|G\|\)\s+RMS\(G\)(?:\s+.*)?", re.I)
_TABLE_ROW = re.compile(rf"([0-9]{{1,9}})\s+({_NUMBER})\s+({_NUMBER})\s+{_NUMBER}\s+{_NUMBER}(?:\s+(.*))?")
_TS_MARKER = re.compile(r"<=\s*TS\s*$", re.I)
_TRAJECTORY = re.compile(r"Storing (?:full IRC|forward|backward|downhill) trajectory in\s+\.{3,}\s+(.+)", re.I)
_TRAJECTORY_NAME = re.compile(r"[^/\\:\x00-\x1f]+_IRC_(?:Full|F|B|D)_trj\.xyz", re.I)
_HARTREE_TO_KCAL_MOL = 627.509474
_IRC_ENERGY_TOLERANCE = 5.1e-7  # ORCA prints IRC energies to six decimal places.


@dataclass(frozen=True)
class IrcPoint:
    """An absolute energy (Eh) at a signed IRC step, with optional geometry."""

    coordinate: float
    energy: float
    line: int
    geometry_line: Optional[int] = None
    atoms: tuple[Atom, ...] = ()
    is_transition_state: bool = False
    trajectory_source: Optional[ArtifactRef] = None
    trajectory_frame: Optional[int] = None

    def __post_init__(self):
        if not finite_number(self.coordinate, "IRC step").is_integer():
            raise ValueError("IRC steps must be whole numbers")
        finite_number(self.energy, "IRC energy")
        integer(self.line, "IRC source line", 1)
        require_tuple(self.atoms, "IRC structure")
        if type(self.is_transition_state) is not bool or (self.is_transition_state and self.coordinate != 0):
            raise ValueError("An IRC transition state must be at step zero")
        if self.geometry_line is not None:
            integer(self.geometry_line, "IRC geometry line", 1)
        if self.trajectory_source is not None:
            if (not isinstance(self.trajectory_source, ArtifactRef)
                    or self.trajectory_source.format != "orca-irc-trajectory"
                    or not self.trajectory_source.sha256):
                raise ValueError("IRC trajectory geometry requires an ORCA XYZ source with a digest")
            integer(self.trajectory_frame, "IRC trajectory frame", 1)
        elif self.trajectory_frame is not None:
            raise ValueError("An IRC trajectory frame requires its source file")
        sources = int(self.geometry_line is not None) + int(self.trajectory_source is not None)
        if sources != int(bool(self.atoms)):
            raise ValueError("An IRC structure requires exactly one geometry source")
        for atom in self.atoms:
            if not isinstance(atom, Atom):
                raise ValueError("Invalid atom in IRC structure")
            atom.validate()


@dataclass(frozen=True)
class IrcPath:
    job: str
    points: tuple[IrcPoint, ...]
    complete: bool = False
    trajectory_names: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.job, str) or type(self.complete) is not bool:
            raise ValueError("Invalid IRC job or summary state")
        require_tuple(self.points, "IRC points")
        if not self.points or any(not isinstance(point, IrcPoint) for point in self.points):
            raise ValueError("An IRC path requires energy points")
        if any(left.coordinate >= right.coordinate for left, right in zip(self.points, self.points[1:])):
            raise ValueError("IRC step numbers must increase along the path")
        if len({point.line for point in self.points}) != len(self.points):
            raise ValueError("IRC points require distinct source lines")
        require_tuple(self.trajectory_names, "IRC trajectory filenames")
        if any(not isinstance(name, str) or not _TRAJECTORY_NAME.fullmatch(name) for name in self.trajectory_names):
            raise ValueError("Invalid ORCA IRC trajectory filename")
        if len(set(self.trajectory_names)) != len(self.trajectory_names):
            raise ValueError("IRC trajectory filenames must be distinct")


@dataclass(frozen=True)
class _Row:
    step: int
    energy: float
    relative_energy: float
    line: int
    transition_state: bool


def _table_rows(lines, header, end):
    rows = []
    for index in range(header + 1, end):
        line = lines[index]
        if not line or _DASHES.fullmatch(line):
            if rows:
                return rows, True
            continue
        if not rows and line.casefold().startswith("convergence thresholds"):
            continue
        match = _TABLE_ROW.fullmatch(line)
        if not match:
            return rows, False
        step = int(match[1])
        if rows and step <= rows[-1].step:
            return rows, False
        try:
            row = _Row(step, _finite(match[2]), _finite(match[3]), index + 1, bool(_TS_MARKER.search(match[4] or "")))
        except ValueError:
            return rows, False
        rows.append(row)
    return rows, False


def _initial_state(lines, start, module, expected_atoms):
    """Use the geometry and energy of the last single point before the IRC."""
    headings = {}
    energy_line = None
    for index in range(module - 1, start - 1, -1):
        line = lines[index]
        if line.strip("* ").casefold() == _SUMMARY or _DIRECTION.fullmatch(line.strip("* ")):
            break
        if energy_line is None:
            match = FINAL_ENERGY.fullmatch(line)
            if match:
                try:
                    energy = _finite(match[1])
                except ValueError:
                    return None
                energy_line = index + 1
            elif _COORDINATE_HEADING.fullmatch(line):
                return None
        elif heading := _COORDINATE_HEADING.fullmatch(line):
            unit = heading.lastgroup
            if unit == "unsupported" or unit in headings:
                break
            headings[unit] = index + 1
            if unit == "angstrom":
                break
        elif FINAL_ENERGY.fullmatch(line):
            break
    if energy_line is None:
        return None
    angstrom, bohr = headings.get("angstrom"), headings.get("bohr")
    if angstrom or bohr:
        try:
            atoms = cartesian_atoms(lines, angstrom, bohr)
        except ValueError:
            pass
        else:
            if expected_atoms is None or len(atoms) == expected_atoms:
                return energy, energy_line, angstrom or bohr, atoms
    return energy, energy_line, None, ()


def _summary_points(rows, direction, branches, offset):
    ts_rows = [row for row in rows if row.transition_state]
    directional = direction in ("forward and backward", "forward-only", "backward-only") or bool(
        {"forward", "backward"} & branches.keys()
    )
    if len(ts_rows) > 1 or (not ts_rows and directional):
        return []
    origin = ts_rows[0].step if ts_rows else 1
    backward = direction == "backward-only" or (
        direction is None and set(branches) == {"backward"} and origin == rows[0].step
    )
    sign = -1 if backward else 1
    return [IrcPoint(float(sign * (row.step - origin)), row.energy, row.line + offset,
                     is_transition_state=row.transition_state) for row in rows]


def _iteration_points(branches, initial_state, offset):
    points = []
    for direction, rows in branches.items():
        shift = 0 if direction == "downhill" else 1
        sign = -1 if direction == "backward" else 1
        points.extend(IrcPoint(float(sign * (row.step + shift)), row.energy, row.line + offset)
                      for row in rows)
    starting_rows = [rows[0] for direction, rows in branches.items()
                     if direction != "downhill" and rows and rows[0].step == 0]
    if initial_state and starting_rows and "downhill" not in branches:
        energy, line, _, _ = initial_state
        if all(isclose(energy, row.energy - row.relative_energy / _HARTREE_TO_KCAL_MOL, rel_tol=0.0,
                       abs_tol=_IRC_ENERGY_TOLERANCE) for row in starting_rows):
            points.append(IrcPoint(0.0, energy, line + offset, is_transition_state=True))
    return points


def _parse_path(lines, start, module, end, offset, job):
    direction = configured = None
    trajectory_names = []
    branches = {}
    summary_rows = []
    in_summary = terminated = False
    expected_atoms = None
    for index in range(module, end):
        line = lines[index]
        heading = line.strip("* ").strip()
        if heading.casefold() == _SUMMARY:
            in_summary = True
        elif match := _DIRECTION.fullmatch(heading):
            direction = match[1].casefold()
            if direction in branches:
                return None
            branches[direction] = []
        elif match := _SETTINGS_DIRECTION.fullmatch(line):
            configured = match[1].casefold()
        elif match := _ATOM_COUNT.fullmatch(line):
            expected_atoms = int(match[1])
        elif match := _TRAJECTORY.fullmatch(line):
            name = match[1]
            if _TRAJECTORY_NAME.fullmatch(name) and name not in trajectory_names:
                trajectory_names.append(name)
        elif match := _TABLE_HEADER.fullmatch(line):
            if in_summary and match[1].casefold() == "step":
                summary_rows, terminated = _table_rows(lines, index, end)
                break
            if direction and match[1].casefold() == "iteration":
                branches[direction], _ = _table_rows(lines, index, end)
    if "downhill" in branches and len(branches) > 1:
        return None
    initial_state = _initial_state(lines, start, module, expected_atoms)
    points = _summary_points(summary_rows, configured, branches, offset) if summary_rows else []
    complete = bool(points) and terminated and all(row.step == i for i, row in enumerate(summary_rows, 1))
    if not complete:
        summarized = {point.coordinate for point in points}
        points.extend(point for point in _iteration_points(branches, initial_state, offset)
                      if point.coordinate not in summarized)
    if not points:
        return None
    if initial_state:
        energy, _, geometry_line, atoms = initial_state
        if atoms:
            points = [replace(point, geometry_line=geometry_line + offset, atoms=atoms)
                      if point.coordinate == 0.0 and isclose(point.energy, energy, rel_tol=0.0,
                                                             abs_tol=_IRC_ENERGY_TOLERANCE) else point
                      for point in points]
    return IrcPath(job, tuple(sorted(points, key=lambda point: point.coordinate)), complete, tuple(trajectory_names))


def parse_irc_paths(section, offset=0, job="") -> tuple[IrcPath, ...]:
    """Read signed ORCA IRC steps from a single printed job section."""
    lines = [line.strip() for line in (section.splitlines() if isinstance(section, str) else section)]
    modules = [index for index, line in enumerate(lines) if line.strip("* ").casefold() == _MODULE]
    if not modules:
        module = next((index for index, line in enumerate(lines)
                       if line.strip("* ").casefold() == _SUMMARY or _DIRECTION.fullmatch(line.strip("* "))), None)
        if module is None:
            return ()
        modules = [module]
    paths = []
    start = 0
    for module, end in zip(modules, [*modules[1:], len(lines)]):
        if path := _parse_path(lines, start, module, end, offset, job):
            paths.append(path)
        start = module + 1
    return tuple(paths)
