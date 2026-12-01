"""Read the native input deck echoed for each calculation in an ORCA output."""

from dataclasses import dataclass, replace
import re
from typing import Optional

from ..core.models import CalculationSpec, Molecule
from ._native_output import _coordinate_headings, _electronic_state, _input_echo, cartesian_atoms
from .input import inline_coordinate
from .log_sections import SUBJOB, job_sections
from .preview import parse_preview


_ECHO_ROW = re.compile(r"\s*\|\s*([0-9]{1,9})> ?(.*)")
_INPUT_END = re.compile(r"\s*\*+\s*END OF INPUT\s*\*+\s*", re.I)
_SEPARATOR = re.compile(r"\s*=+\s*")
_FILENAME = re.compile(r"\s*NAME\s*=\s*.+", re.I)
_FILE_GEOMETRY = re.compile(r"\*\s*(?:xyzfile|pdbfile)\b.*", re.I)
_INLINE_GEOMETRY = re.compile(r"\*\s*xyz\b.*", re.I)
_MPI_CORES = re.compile(r"\**\s*Program running with ([0-9]{1,9}) parallel MPI[- ]processes\s*\**", re.I)
_MAXCORE = re.compile(r"NOTE:\s*MaxCore\s*=\s*([0-9]{1,9})\s*MB was set to\s+.+", re.I)
_NEB = re.compile(r"(?:(?:fast|loose|tight|zoom)-)?neb(?:-(?:ts|ci|idpp))?", re.I)
_DIRECTIVES = frozenset(("moread", "nomoread", "calcguessenergy", "noiter", "scnl", "usesym", "nosym",
                         "normalprint", "largeprint", "miniprint"))
_FILENAME_BLOCK = re.compile(r'%(?:base|moinp)\s+(?:"[^"]+"|\S+)', re.I)
_BASIS = re.compile(r"Your calculation utilizes the basis:\s*(\S+)", re.I)


@dataclass(frozen=True)
class LogInputSettings:
    job: str
    line: int
    input_text: str
    calculation: Optional[CalculationSpec]
    charge: Optional[int]
    multiplicity: Optional[int]
    error: str = ""

    def __post_init__(self):
        if not isinstance(self.job, str) or type(self.line) is not int or self.line < 1:
            raise ValueError("Invalid ORCA input source line or job label")
        if not isinstance(self.input_text, str) or not self.input_text.strip() or not isinstance(self.error, str):
            raise ValueError("ORCA input settings require native text and a text diagnostic")
        if self.charge is not None and (type(self.charge) is not int or not -2**31 <= self.charge < 2**31):
            raise ValueError("Invalid total charge in ORCA input settings")
        if self.multiplicity is not None and (type(self.multiplicity) is not int or not 1 <= self.multiplicity < 2**31):
            raise ValueError("Invalid multiplicity in ORCA input settings")
        if self.calculation is not None:
            if not isinstance(self.calculation, CalculationSpec):
                raise ValueError("Invalid ORCA calculation settings")
            self.calculation.validate()


def _echoes(lines):
    for index, line in enumerate(lines):
        if line.strip().casefold() != "input file":
            continue
        start = index + 1
        while start < len(lines) and (_SEPARATOR.fullmatch(lines[start]) or _FILENAME.fullmatch(lines[start])
                                      or not lines[start].strip()):
            start += 1
        payload = []
        for cursor in range(start, len(lines)):
            row = lines[cursor]
            match = _ECHO_ROW.fullmatch(row)
            if _INPUT_END.fullmatch(row):
                if any(line.strip() for line in payload):
                    yield start, payload
                break
            if match is None or int(match[1]) != cursor - start + 1:
                break
            if _INPUT_END.fullmatch(match[2]):
                if any(line.strip() for line in payload):
                    yield start, payload
                break
            payload.append(match[2])


def _values(stripped_lines, pattern):
    return {match[1] for line in stripped_lines if (match := pattern.fullmatch(line))}


def _normalize_inline_end(lines):
    """The native inline XYZ block also accepts an `end` terminator."""
    rows = list(lines)
    in_xyz = False
    for index, line in enumerate(lines):
        content, delimiter, comment = line.partition("#")
        content = content.strip()
        if in_xyz and content.casefold() == "end":
            rows[index] = "*" + (" #" + comment if delimiter else "")
        if in_xyz and content.casefold() in ("*", "end"):
            in_xyz = False
        elif _INLINE_GEOMETRY.fullmatch(content):
            in_xyz = True
    return rows


def _substitute_printed_geometry(lines, output, charge, multiplicity):
    """Represent a referenced or inherited geometry using only printed coordinates."""
    if charge is None or multiplicity is None:
        return lines
    file_rows = [index for index, line in enumerate(lines) if _FILE_GEOMETRY.fullmatch(line.lstrip())]
    inline = any(line.lstrip().startswith("*") or re.match(r"\s*%coords\b", line, re.I) for line in lines)
    if inline and len(file_rows) != 1:
        return lines
    headings, bohr, _ = _coordinate_headings(output)
    for ang in headings or (None,):
        try:
            # Å rows do not need Bohr corroboration to read the element identities.
            atoms = cartesian_atoms(output, ang, None if ang is not None else next(iter(bohr), None))
        except ValueError:
            continue
        block = [f"* xyz {charge} {multiplicity}"]
        block.extend(f"{a.element} {inline_coordinate(a.x)} {inline_coordinate(a.y)} {inline_coordinate(a.z)}"
                     for a in atoms)
        block.append("*")
        if len(file_rows) == 1:
            index, = file_rows
            return [*lines[:index], *block, *lines[index + 1:]]
        return [*lines, *block]
    return lines


def _words(lines):
    return {word.casefold() for line in lines if line.lstrip().startswith("!")
            for word in line.lstrip()[1:].partition("#")[0].split()}


def _supported_projection(lines, *, omit_file_controls):
    words = _words(lines)
    workflow = {word for word in words if _NEB.fullmatch(word)}
    blocks = {"output"} if omit_file_controls else set()
    if workflow:
        blocks.add("neb")
        frequencies = words & {"freq", "numfreq", "anfreq"}
        if frequencies and not words.intersection(("optts", "opt")):
            workflow.update(frequencies)
            blocks.add("freq")
    if "irc" in words and (workflow or words.intersection(("optts", "opt"))):
        workflow.add("irc")
        blocks.add("irc")
    omitted = workflow | (words & _DIRECTIVES) if omit_file_controls else workflow
    warnings = sorted(omitted)
    projected = []
    skipped = None
    for line in lines:
        content = line.partition("#")[0].strip()
        if skipped is not None:
            if content.startswith(("%", "*", "!")):
                # Unrecognized block boundary. Never absorb a different input directive.
                return lines, ()
            if re.search(r"\bend\s*$", content, re.I):
                skipped = None
            continue
        if content.startswith("!"):
            route = [word for word in content[1:].split() if word.casefold() not in omitted]
            _, delimiter, comment = line.partition("#")
            projected.append("! " + " ".join(route) + (" #" + comment if delimiter else ""))
        elif omit_file_controls and _FILENAME_BLOCK.fullmatch(content):
            warnings.append(content.split()[0].lower())
        elif (block := re.match(r"%([a-z]+)\b", content, re.I)) and block[1].lower() in blocks:
            warnings.append("%" + block[1].lower())
            if not re.search(r"\bend\s*$", content, re.I):
                skipped = block[1]
        else:
            projected.append(line)
    return (lines, ()) if skipped is not None else (projected, tuple(dict.fromkeys(warnings)))


def _parse_controls(lines, output, job, base):
    empty = Molecule("ORCA input", ())
    words = _words(lines)
    has_pal = any(re.match(r"\s*%pal\b", line, re.I) for line in lines) or any(
        re.fullmatch(r"pal[0-9]+", word) for word in words)
    has_memory = any(re.match(r"\s*%maxcore\b", line, re.I) for line in lines)
    warnings = []
    try:
        _, _, spec, _ = parse_preview("\n".join(lines), empty, base)
    except (ValueError, OverflowError) as exc:
        alternatives = []
        for cleanup in (False, True):
            projected, omitted = _supported_projection(lines, omit_file_controls=cleanup)
            if omitted:
                alternatives.append((projected, omitted))
        bases = _values(output, _BASIS)
        if len(bases) == 1:
            basis, = bases
            if basis.casefold() not in words:
                alternatives.extend(([*deck, "! " + basis], removed) for deck, removed in ((lines, ()), *alternatives))
        for deck, removed in alternatives:
            try:
                _, _, spec, _ = parse_preview("\n".join(deck), empty, base)
            except (ValueError, OverflowError):
                continue
            if removed:
                warnings.append("Settings kept in the native input only: " + ", ".join(removed))
            break
        else:
            return None, str(exc)
    if not has_pal:
        observed_cores = _values(output, _MPI_CORES)
        if len(observed_cores) == 1:
            spec = replace(spec, cores=int(next(iter(observed_cores))))
        elif not observed_cores and not job and not any(
                re.match(r"\s*(?:%compound|\$new_job)\b", line, re.I) for line in lines):
            spec = replace(spec, cores=1)  # A standalone input without PAL requests serial execution.
        else:
            spec = replace(spec, cores=base.cores)
            warnings.append("The input does not specify the process count; the form uses its default.")
    if not has_memory:
        observed_memory = _values(output, _MAXCORE)
        if len(observed_memory) == 1:
            spec = replace(spec, maxcore_mb=int(next(iter(observed_memory))))
        else:
            spec = replace(spec, maxcore_mb=base.maxcore_mb)
            warnings.append("The input does not specify MaxCore; the form uses its default.")
    return spec, "\n".join(warnings)


def log_input_settings(lines, base=None, *, sections=None):
    """Read available structured settings and preserve the native echo for each printed job."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    base = base if base is not None else CalculationSpec()
    if sections is None:
        sections = job_sections(lines)
    numbered = any(SUBJOB.fullmatch(lines[start]) for start, _ in sections)
    settings = []
    for number, (start, end) in enumerate(sections, 1):
        section = lines[start:end]
        echoes = tuple(_echoes(section))
        if not echoes:
            continue
        printed = SUBJOB.fullmatch(section[0])
        if len(sections) == 1:
            job = ""
        elif number == 1 and numbered and printed is None:
            job = "Main job"
        else:
            job = f"Job {printed[1] if printed else number}"
        output = [line.strip() for line in section]
        charge, multiplicity, _, _, issue = _electronic_state(output, _input_echo(output), None, None, ())
        # The native reader accepts a wider range than the editable form.
        form_charge = charge if charge is not None and -2**31 <= charge < 2**31 else None
        form_mult = multiplicity if multiplicity is not None and 1 <= multiplicity < 2**31 else None
        for first, payload in echoes:
            text = "\n".join(payload) + "\n"
            if issue is not None and issue.code == "conflicting_electronic_state":
                calculation, error = None, issue.message
            else:
                parsed_lines = _substitute_printed_geometry(_normalize_inline_end(payload), output, charge, multiplicity)
                calculation, error = _parse_controls(parsed_lines, output, job, base)
            settings.append(LogInputSettings(job, start + first + 1, text, calculation, form_charge, form_mult, error))
    return tuple(settings)
