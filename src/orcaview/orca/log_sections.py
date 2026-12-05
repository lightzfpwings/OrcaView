"""Locate calculation boundaries in ORCA output while retaining source line numbers."""

import re
from .log_progress import checked_rows


SUBJOB = re.compile(r"\s*\**\s*(?:COMPOUND JOB|JOB (?:NUMBER|NO\.))\s*[:#]?\s*(\d+)\s*\**\s*", re.I)
BANNER = re.compile(r"\s*\*\s*O\s+R\s+C\s+A\s*\*\s*", re.I)
_VERSION = re.compile(r"\s*Program Version\s+\d", re.I)


def job_sections(lines, check=None):
    """Partition printed subjobs without treating ORCA's lists of contributors as headers."""
    starts = [0]
    seen_version = False
    seen_banner = False
    for index, line in enumerate(checked_rows(lines, check)):
        initial = line.lstrip()[:1].casefold()
        if initial in ("*", "c", "j") and SUBJOB.fullmatch(line):
            starts.append(index)
        elif initial == "*" and BANNER.fullmatch(line):
            if seen_banner or seen_version:
                starts.append(index)
                seen_version = False
            seen_banner = True
        elif initial == "p" and _VERSION.match(line):
            if seen_version:
                starts.append(index)
            seen_version = True
    return tuple((start, end) for start, end in zip(starts, [*starts[1:], len(lines)]) if start < end)
