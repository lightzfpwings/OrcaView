"""Index candidate rows for full-line ORCA output patterns."""

from heapq import merge
import re

from .log_sections import BANNER
from .log_progress import checked_rows

NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[EeDd][+-]?[0-9]+)?"
_ENERGY_LABEL = r"FINAL\s+SINGLE\s+POINT\s+ENERGY"
ENERGY_HEADING = re.compile(_ENERGY_LABEL + r"\b.*", re.I)
FINAL_ENERGY = re.compile(_ENERGY_LABEL + rf"\s+({NUMBER})(?:\s+(?:Eh|Hartree))?"
                          r"(?:\s+\((Wavefunction not fully converged)!?\))?", re.I)
NORMAL_END = re.compile(r"\**\s*ORCA\s+TERMINATED\s+NORMALLY\s*\**", re.I)
ABNORMAL_END = re.compile(r"\**\s*(?:ORCA\s+(?:FINISHED\s+BY\s+ERROR\s+TERMINATION|"
                          r"TERMINATED\s+ABNORMALLY)|ERROR\s+TERMINATION)\b(?:[\s:!.*].*)?", re.I)
JOB_DIRECTIVE = re.compile(r"\**\s*(?:COMPOUND\s+JOB\b|JOB\s+(?:NUMBER|NO\.)\s*[:#]?\s*\d|"
                           r"(?:\|\s*\d+>\s*)?(?:\$\s*NEW_JOB\b|%COMPOUND\b)).*", re.I)
SCF_EVENT = re.compile(
    r"\**\s*(?:SCF\s+(?P<converged>CONVERGED\s+AFTER\s+[0-9]+\s+CYCLES?)|"
    r"(?:WARNING(?:\s*\(ORCA_[A-Z0-9_]+\))?\s*:\s*(?:THE\s+)?)?"
    r"SCF\s+(?:NOT\s+CONVERGED|DID\s+NOT\s+CONVERGE)(?:\s+AFTER\s+[0-9]+\s+CYCLES?)?"
    r"(?:,\s*BUT\s+SCFConvIgnored\s+IS\s+TRUE)?)[.!]?\s*\**", re.I,
)
OPTIMIZATION_EVENT = re.compile(
    r"\**\s*(?:(?P<converged>THE OPTIMIZATION HAS CONVERGED)|THE OPTIMIZATION HAS NOT CONVERGED|"
    r"(?:THE )?OPTIMIZATION DID NOT CONVERGE(?: BUT REACHED THE MAXIMUM NUMBER OF)?|"
    r"MAXIMUM NUMBER OF OPTIMIZATION CYCLES REACHED)[.!]?\s*\**", re.I,
)
VERSION_ROW = re.compile(r"PROGRAM\s+VERSION\s+\d.*", re.I)
_CALCULATION_ROWS = (SCF_EVENT, OPTIMIZATION_EVENT, ENERGY_HEADING, BANNER, VERSION_ROW, JOB_DIRECTIVE,
                     re.compile(r"\**\s*(?:SCF\s+ITERATIONS|GEOMETRY OPTIMIZATION CYCLE)\b.*", re.I))


def calculation_after_termination(lines, end_line):
    """Check for an unfinished appended calculation after a one-based normal exit line."""
    for i in range(end_line, len(lines)):
        row = lines[i].strip()
        if any(pattern.fullmatch(row) for pattern in _CALCULATION_ROWS):
            return True
    return False


class OutputRows:
    def __init__(self, lines, check=None):
        self.check = check
        self.rows = tuple(line.strip() for line in checked_rows(lines, check))
        self._indices = {}
        for index, row in enumerate(checked_rows(self.rows, check)):
            initial = row[:1]
            if initial == "*":
                initial = row.lstrip("*").lstrip()[:1]
            if initial.isalpha() or initial in ("|", "$", "%"):
                # Keep non-ASCII initials eligible for re.IGNORECASE matches.
                key = initial.upper() if initial.isascii() else None
                self._indices.setdefault(key, []).append(index)

    def matches(self, initials, pattern):
        """Find complete matches in source order, using 1-based row numbers."""
        expression = re.compile(pattern, re.I) if isinstance(pattern, str) else pattern
        groups = [self._indices.get(initial, ()) for initial in initials]
        if None in self._indices:
            groups.append(self._indices[None])
        candidates = groups[0] if len(groups) == 1 else merge(*groups)
        for index in checked_rows(candidates, self.check):
            match = expression.fullmatch(self.rows[index])
            if match:
                yield index + 1, match

    def line_numbers(self, initials, pattern):
        return [number for number, _ in self.matches(initials, pattern)]

    def convergence_events(self, initials, pattern):
        return [(line, bool(match["converged"])) for line, match in self.matches(initials, pattern)]
