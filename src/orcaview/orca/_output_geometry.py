"""Read ORCA coordinate tables, their units and the reported electronic state."""

from dataclasses import dataclass
from math import isclose, isfinite
import re
from typing import Optional

from ..core._validation import Versioned
from ..core.elements import ATOMIC_NUMBERS
from ..core.models import Atom, Molecule
from ..core.units import BOHR_IN_ANGSTROM


_NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[EeDd][+-]?[0-9]+)?"
_INT = r"[+-]?[0-9]{1,18}"
_ELEMENT = r"[A-Z][a-z]?"
_DASHES = re.compile(r"-{3,}")
_COORDINATE_HEADING = re.compile(
    r"CARTESIAN COORDINATES\s+\((?:(?P<angstrom>ANGSTROEM)|(?P<bohr>A\.U\.)|(?P<unsupported>.*))\)", re.I,
)
_XYZ_ROW = re.compile(rf"({_ELEMENT})\s+({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})")
_AU_ROW = re.compile(
    rf"([0-9]{{1,18}})\s+({_ELEMENT})\s+({_NUMBER})(\*?)\s+[0-9]+\s+{_NUMBER}"
    rf"\s+({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})"
)
_ECHO_STATE = re.compile(rf"\*\s*XYZ(FILE)?\s+({_INT})\s+({_INT})(?:\s+(.+))?", re.I)


@dataclass(frozen=True)
class OutputIssue(Versioned):
    code: str
    message: str
    line: Optional[int] = None


def _matches(lines, pattern):
    expression = re.compile(pattern, re.I)
    for line_number, line in enumerate(lines, start=1):
        match = expression.fullmatch(line)
        if match:
            yield line_number, match


def _line_numbers(lines, pattern):
    return [line_number for line_number, _ in _matches(lines, pattern)]


def _coordinate_headings(lines):
    by_unit = {"angstrom": [], "bohr": [], "unsupported": []}
    for number, line in enumerate(lines, 1):
        match = _COORDINATE_HEADING.fullmatch(line)
        if match:
            by_unit[match.lastgroup].append(number)
    return by_unit["angstrom"], by_unit["bohr"], by_unit["unsupported"]


def _input_echo(lines):
    return [(line, match[1].partition("#")[0].strip())
            for line, match in _matches(lines, r"\|\s*[0-9]+>\s*(.*)")]


def _finite(token):
    value = float(token.replace("D", "E").replace("d", "e"))
    if not isfinite(value):
        raise ValueError("The number is outside the finite floating-point range")
    return value


def _table(lines, heading):
    """Read a dashed ORCA table as indexed, contiguous source rows."""
    if heading >= len(lines) or not _DASHES.fullmatch(lines[heading]):
        raise ValueError("The table is missing its header separator")
    for index in range(heading + 1, len(lines)):
        line = lines[index]
        if not line or _DASHES.fullmatch(line):
            break
        yield index + 1, line


def _geometry(lines, angstrom, bohr, scf_line):
    if len(angstrom) != 1:
        if angstrom:
            return (), angstrom[0], OutputIssue("ambiguous_geometry", "Multiple coordinate tables in angstroms were found.", angstrom[1])
        return (), None, OutputIssue("missing_geometry", "No actual Cartesian coordinate table in angstroms was found.")
    heading = angstrom[0]
    atoms = []
    row_number = heading
    try:
        for row_number, row in _table(lines, heading):
            match = _XYZ_ROW.fullmatch(row)
            if not match or match[1] not in ATOMIC_NUMBERS:
                raise ValueError("The coordinate table in angstroms has an unknown element or malformed row")
            atoms.append(Atom(match[1], *(_finite(value) for value in match.groups()[1:])))
        if not atoms:
            raise ValueError("The coordinate table in angstroms is empty")
    except ValueError as error:
        return (), heading, OutputIssue("invalid_geometry", str(error), row_number)
    count_before_scf = False
    for line, match in _matches(lines, r"NUMBER OF ATOMS\s*\.{3,}\s*([0-9]{1,18})"):
        if int(match[1]) != len(atoms):
            return (), heading, OutputIssue("conflicting_geometry", "The actual coordinates do not match the reported atom count.", line)
        if heading < line and (scf_line is None or line < scf_line):
            count_before_scf = True
    if bohr:
        conflict = _crosscheck_bohr(lines, heading, bohr, atoms, scf_line)
        if conflict is not None:
            return (), heading, conflict
    elif not count_before_scf:
        return tuple(atoms), heading, OutputIssue(
            "missing_atom_count", "Missing Bohr coordinates or precalculation atom count to verify the coordinate table in angstroms.", heading,
        )
    return tuple(atoms), heading, None


def bohr_nuclear_charges(lines, heading, atoms):
    """Read ZA only from a Bohr table that corroborates the selected geometry."""
    rows = iter(_table(lines, heading))
    _, columns = next(rows, (0, ""))
    if columns.upper().split() != ["NO", "LB", "ZA", "FRAG", "MASS", "X", "Y", "Z"]:
        raise ValueError
    charges = []
    has_ecp = False
    for index, atom in enumerate(atoms):
        match = _AU_ROW.fullmatch(next(rows, (0, ""))[1])
        if not match or int(match[1]) != index or match[2] != atom.element:
            raise ValueError
        charge, atomic_number = _finite(match[3]), ATOMIC_NUMBERS[atom.element]
        if match[4]:
            if not charge.is_integer() or not 0 < charge < atomic_number:
                raise ValueError
            has_ecp = True
        elif charge != atomic_number:
            raise ValueError
        converted = (_finite(value) * BOHR_IN_ANGSTROM for value in match.groups()[4:])
        if not all(isclose(ang, au, rel_tol=0.0, abs_tol=1e-6)
                   for ang, au in zip((atom.x, atom.y, atom.z), converted)):
            raise ValueError
        charges.append(charge)
    if has_ecp and next(rows, (0, ""))[1].casefold() != "* core charge reduced due to ecp":
        raise ValueError
    if next(rows, None) is not None:
        raise ValueError
    return tuple(charges)


def cartesian_atoms(lines, angstrom, bohr):
    """Read printed coordinates in angstroms, checking Bohr rows when present."""
    atoms = []
    if angstrom:
        for _, row in _table(lines, angstrom):
            match = _XYZ_ROW.fullmatch(row)
            if not match or match[1] not in ATOMIC_NUMBERS:
                raise ValueError("Malformed Cartesian coordinates in angstroms")
            atoms.append(Atom(match[1], *map(_finite, match.groups()[1:])))
    elif bohr:
        rows = iter(_table(lines, bohr))
        next(rows, None)  # The cross-check below validates the column names.
        for _, row in rows:
            if row.startswith("*"):
                break
            match = _AU_ROW.fullmatch(row)
            if not match or match[2] not in ATOMIC_NUMBERS:
                raise ValueError("Malformed Cartesian coordinates in Bohr")
            atoms.append(Atom(match[2], *(_finite(value) * BOHR_IN_ANGSTROM for value in match.groups()[4:])))
    if not atoms:
        raise ValueError("No Cartesian coordinates were found")
    if bohr:
        bohr_nuclear_charges(lines, bohr, atoms)
    return tuple(atoms)


def _crosscheck_bohr(lines, heading, bohr, atoms, scf_line):
    row_number = bohr[0]
    try:
        if len(bohr) != 1 or row_number <= heading or (scf_line is not None and row_number >= scf_line):
            raise ValueError
        bohr_nuclear_charges(lines, row_number, atoms)
    except ValueError:
        return OutputIssue(
            "conflicting_geometry", "The Bohr table format, atom identities or unit conversion disagree with the table in angstroms.", row_number,
        )
    return None


def _electronic_state(lines, echoed_lines, geometry_line, scf_line, atoms):
    charges = [(line, match[1]) for line, match in _matches(lines, r"TOTAL CHARGE\s+CHARGE\s*\.{3,}\s*(.*)")]
    multiplicities = [(line, match[1]) for line, match in _matches(lines, r"MULTIPLICITY\s+MULT\s*\.{3,}\s*(.*)")]
    echo_states = []
    for line, echoed in echoed_lines:
        match = _ECHO_STATE.fullmatch(echoed)
        if match and (bool(match[1]) == bool(match[4])):
            echo_states.append(line)
            charges.append((line, match[2]))
            multiplicities.append((line, match[3]))
    charge_line = charges[0][0] if charges else None
    multiplicity_line = multiplicities[0][0] if multiplicities else None
    charge = multiplicity = None
    try:
        if len(echo_states) > 1 or (geometry_line is not None and any(line >= geometry_line for line in echo_states)):
            raise ValueError("The input echo contains multiple geometries or follows the actual geometry table.")
        for entries in (charges, multiplicities):
            if any(not re.fullmatch(_INT, value) for _, value in entries):
                raise ValueError("Total charge and multiplicity must be explicit integers.")
            if len({int(value) for _, value in entries}) > 1:
                raise ValueError("Charge or multiplicity in the output and input echo disagree.")
            if scf_line is not None and any(line >= scf_line for line, _ in entries):
                raise ValueError("Electronic state information appears after the SCF evidence.")
        if charge_line is not None:
            charge = int(charges[0][1])
        if multiplicity_line is not None:
            multiplicity = int(multiplicities[0][1])
        if charge is None or multiplicity is None:
            return charge, multiplicity, charge_line, multiplicity_line, OutputIssue(
                "missing_electronic_state", "No unambiguous total charge or spin multiplicity was found.", geometry_line,
            )
        if multiplicity < 1:
            raise ValueError("Spin multiplicity must be a positive integer.")
        if atoms:
            Molecule("ORCA output", atoms, charge=charge, multiplicity=multiplicity).validate()
    except ValueError as error:
        return None, None, charge_line, multiplicity_line, OutputIssue(
            "conflicting_electronic_state", str(error), charge_line or multiplicity_line,
        )
    return charge, multiplicity, charge_line, multiplicity_line, None


def reported_geometry(text):
    """Read one explicit structure for a report, including a converged optimisation's final evaluation."""
    lines = tuple(line.strip() for line in text.splitlines())
    headings, bohr_headings, _ = _coordinate_headings(lines)
    stationary = _line_numbers(lines, r"\*+\s*FINAL ENERGY EVALUATION AT THE STATIONARY POINT\s*\*+")
    if len(headings) == 1:
        heading = headings[0]
    elif stationary:
        heading = next((line for line in headings if line > stationary[-1]), None)
    else:
        return None
    if heading is None:
        return None
    end = next((line for line in headings if line > heading), len(lines) + 1)
    bohr = [n for n in bohr_headings if heading < n < end]
    atoms, _, issue = _geometry(lines, [heading], bohr, None)
    if issue:
        return None
    charge, mult, _, _, issue = _electronic_state(lines, _input_echo(lines), None, None, atoms)
    return None if issue else (atoms, charge, mult, heading)
