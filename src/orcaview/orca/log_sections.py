"""Locate calculation boundaries in ORCA output while retaining source line numbers."""

import re


SUBJOB = re.compile(r"\s*\**\s*(?:COMPOUND JOB|JOB (?:NUMBER|NO\.))\s*[:#]?\s*(\d+)\s*\**\s*", re.I)
_BANNER = re.compile(r"\s*\*\s*O\s+R\s+C\s+A\s*\*\s*", re.I)
_VERSION = re.compile(r"\s*Program Version\s+\d", re.I)


def job_sections(lines):
    """Partition printed subjobs without treating ORCA's lists of contributors as headers."""
    starts = [0]
    seen_version = False
    seen_banner = False
    for index, line in enumerate(lines):
        if SUBJOB.fullmatch(line):
            starts.append(index)
        elif _BANNER.fullmatch(line):
            if seen_banner or seen_version:
                starts.append(index)
                seen_version = False
            seen_banner = True
        elif _VERSION.match(line):
            if seen_version:
                starts.append(index)
            seen_version = True
    return tuple((start, end) for start, end in zip(starts, [*starts[1:], len(lines)]) if start < end)
