"""ORCA optimizer convergence criteria with the printed decision and source row."""

from dataclasses import dataclass
import re

from orcaview.core._validation import finite_number, integer
from ._output_geometry import _finite
from ._output_rows import NUMBER


CRITERIA = ("RMS gradient", "MAX gradient", "RMS step", "MAX step")
_NAMES = {name.casefold(): name for name in CRITERIA}
_HEAD = re.compile(r"Item\s+value\s+Tolerance\s+Converged", re.I)
_ROW = re.compile(rf"(RMS\s+gradient|MAX\s+gradient|RMS\s+step|MAX\s+step)\s+"
                  rf"({NUMBER})\s+({NUMBER})\s+(YES|NO)", re.I)


@dataclass(frozen=True)
class OptimizationCriterion:
    energy_line: int
    name: str
    value: float
    threshold: float
    converged: bool
    line: int

    def __post_init__(self):
        integer(self.energy_line, "Optimization energy line", 1)
        integer(self.line, "Convergence source line", self.energy_line + 1)
        finite_number(self.value, "Convergence value")
        finite_number(self.threshold, "Convergence threshold")
        if self.name not in CRITERIA or self.threshold < 0 or type(self.converged) is not bool:
            raise ValueError("Invalid optimization convergence criterion")


def read_criteria(lines, heading, energy_line, offset):
    if heading + 2 >= len(lines) or not _HEAD.fullmatch(lines[heading + 1]):
        return
    if not re.fullmatch(r"-+", lines[heading + 2]):
        return
    found = {}
    for i in range(heading + 3, len(lines)):
        row = lines[i]
        if not row or row.startswith(("-", "|", "*")):
            break
        if row.lower().startswith("energy change"):
            continue
        match = _ROW.fullmatch(row)
        if match is None:
            if row.upper().startswith(("RMS ", "MAX ")):
                continue  # Retain any other complete rows in a partial table.
            break
        name = _NAMES[" ".join(match[1].lower().split())]
        if name in found:
            found[name] = None  # An ambiguous row cannot supply a unique printed decision.
            continue
        try:
            found[name] = OptimizationCriterion(energy_line + offset, name, _finite(match[2]), _finite(match[3]),
                                                match[4].upper() == "YES", i + 1 + offset)
        except ValueError:
            continue
    yield from (item for item in found.values() if item is not None)
