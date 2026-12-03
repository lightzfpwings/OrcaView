"""Index candidate rows for full-line ORCA output patterns."""

from heapq import merge
import re


class OutputRows:
    def __init__(self, lines):
        self.rows = tuple(line.strip() for line in lines)
        self._indices = {}
        for index, row in enumerate(self.rows):
            initial = row[:1]
            if initial == "*":
                initial = row.lstrip("*").lstrip()[:1]
            if initial.isalpha() or initial in ("|", "$"):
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
        for index in candidates:
            match = expression.fullmatch(self.rows[index])
            if match:
                yield index + 1, match

    def line_numbers(self, initials, pattern):
        return [number for number, _ in self.matches(initials, pattern)]
