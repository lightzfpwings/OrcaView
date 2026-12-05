"""File-level ORCA observations, kept separate from frame-bound datasets."""

from dataclasses import dataclass, replace
import re
from typing import Tuple

from orcaview.core._validation import finite_number, integer, nonempty
from orcaview.core.provenance import ArtifactRef
from .irc import IrcPath, parse_irc_paths
from .log_input import LogInputSettings, log_input_settings
from ._output_rows import ABNORMAL_END, NORMAL_END, calculation_after_termination
from .log_properties import LogProperty, OptimizationFrame, _CYCLE_CONTEXT, _read_properties, ranked_properties
from .log_sections import SUBJOB, job_sections
from .geometry_convergence import OptimizationCriterion
from .log_progress import checked_rows
from .log_spectra import SpectrumTable, parse_log_spectra
from .neb import NebPath, parse_neb_paths
from .normal_modes import NormalModeGroup, parse_normal_modes


_ECHO_LINE = re.compile(r"\s*\|\s*\d+>")


@dataclass(frozen=True)
class LogReport:
    source: ArtifactRef
    properties: Tuple[LogProperty, ...]
    spectra: Tuple[SpectrumTable, ...]
    status: str
    normal_modes: Tuple[NormalModeGroup, ...] = ()
    optimization_frames: Tuple[OptimizationFrame, ...] = ()
    irc_paths: Tuple[IrcPath, ...] = ()
    neb_paths: Tuple[NebPath, ...] = ()
    input_settings: Tuple[LogInputSettings, ...] = ()
    optimization_criteria: Tuple[OptimizationCriterion, ...] = ()

    def __post_init__(self):
        if not isinstance(self.source, ArtifactRef) or self.source.format != "orca-out" or not self.source.sha256:
            raise ValueError("A log report requires an ORCA source file with a digest")
        nonempty(self.status, "Log status")
        if any(not isinstance(group, NormalModeGroup) for group in self.normal_modes):
            raise ValueError("Invalid normal mode group in log report")
        if any(not isinstance(path, IrcPath) for path in self.irc_paths):
            raise ValueError("Invalid IRC path in log report")
        if any(not isinstance(path, NebPath) for path in self.neb_paths):
            raise ValueError("Invalid NEB path in log report")
        if any(not isinstance(settings, LogInputSettings) for settings in self.input_settings):
            raise ValueError("Invalid calculation settings in log report")
        for prop in self.properties:
            for label in (prop.group, prop.label):
                nonempty(label, "Result label")
            finite_number(prop.value, "Calculation results")
            integer(prop.line, "Source line number", 1)
            if not isinstance(prop.context, str) or not isinstance(prop.unit, str):
                raise ValueError("Result context and unit must be text")
        if self.optimization_frames or self.optimization_criteria:
            energy_lines = {prop.line for prop in self.properties
                            if prop.label == "Final single-point energy" and prop.unit == "Eh"
                            and any(_CYCLE_CONTEXT.fullmatch(part) for part in prop.context.split(" · "))}
            frame_lines = set()
            seen = set()
            for criterion in self.optimization_criteria:
                if (not isinstance(criterion, OptimizationCriterion) or criterion.energy_line not in energy_lines
                        or (criterion.energy_line, criterion.name) in seen):
                    raise ValueError("Convergence criteria require distinct metrics and corresponding log energies")
                seen.add((criterion.energy_line, criterion.name))
            for frame in self.optimization_frames:
                if (not isinstance(frame, OptimizationFrame) or frame.energy_line not in energy_lines
                        or frame.energy_line in frame_lines):
                    raise ValueError("Optimization frames require distinct corresponding log energies")
                frame_lines.add(frame.energy_line)
        for table in self.spectra:
            integer(table.source_line, "Spectrum source line", 1)
            for label in (table.kind, table.title, *table.columns):
                nonempty(label, "Spectrum label")
            if not table.columns or not table.rows:
                raise ValueError("A spectrum requires column headings and data")
            for row in table.rows:
                if len(row) != len(table.columns):
                    raise ValueError("Spectrum row does not match the header column count")
                for cell in row:
                    if cell is not None and not isinstance(cell, str):
                        finite_number(cell, "Spectral data")

    def settings_for_job(self, job):
        matches = tuple(settings for settings in self.input_settings if settings.job == job)
        return matches[0] if len(matches) == 1 else None


def parse_log_report(lines, artifact, *, sections=None, progress=None):
    # Preserve source row numbers while dropping echoed input and its comments.
    if isinstance(lines, str):
        lines = lines.splitlines()
    check = progress.check if progress else None
    if progress:
        progress.update("Reading calculation settings", 42)
    if sections is None:
        sections = job_sections(lines, check)
    inputs = log_input_settings(lines, sections=sections, check=check)
    lines = ["" if "|" in line and _ECHO_LINE.match(line) else line for line in checked_rows(lines, check)]
    properties, tables, normal_modes, optimization_frames = [], [], [], []
    irc_paths, neb_paths, criteria = [], [], []
    for n, (start, end) in enumerate(sections, 1):
        section = lines if start == 0 and end == len(lines) else lines[start:end]
        frames = []
        if progress:
            progress.update("Reading result properties", 48 + 34 * start / len(lines))
        props = _read_properties(section, frames, criteria, start, check)
        if progress:
            progress.update("Reading spectra and vibrations", 48 + 34 * (start + .5 * (end - start)) / len(lines))
        spectra = parse_log_spectra(section, check=check)
        printed = SUBJOB.fullmatch(lines[start])
        step = f"Job {(printed[1] if printed else n)}" if len(sections) > 1 else ""
        normal_modes.extend(parse_normal_modes(section, start, step, check=check))
        if progress:
            progress.update("Reading reaction paths", 48 + 34 * (start + .8 * (end - start)) / len(lines))
        irc_paths.extend(parse_irc_paths(section, start, step))
        neb_paths.extend(parse_neb_paths(section, start, step, check=check))
        if start:
            frames = (replace(f, energy_line=f.energy_line + start, geometry_line=f.geometry_line + start)
                      for f in frames)
        optimization_frames.extend(frames)
        if start or step:
            props = (replace(p, line=p.line + start, context=" · ".join(filter(None, (step, p.context))))
                     for p in props)
            spectra = (replace(t, source_line=t.source_line + start, title=" · ".join(filter(None, (step, t.title))))
                       for t in spectra)
        properties.extend(props)
        tables.extend(spectra)
    final_start = sections[-1][0] if sections else 0
    last_normal = next((i + 1 for i in range(len(lines) - 1, final_start - 1, -1)
                        if NORMAL_END.fullmatch(lines[i].strip())), None)
    last_data_line = max([p.line for p in properties] + [t.source_line for t in tables]
                         + [point.line for path in (*irc_paths, *neb_paths) for point in path.points], default=0)
    if any(ABNORMAL_END.fullmatch(line.strip()) for line in checked_rows(lines, check)):
        status = "Abnormal termination recorded"
    elif (last_normal is not None and last_normal >= last_data_line
          and not calculation_after_termination(lines, last_normal)):
        status = "Normal termination"
    else:
        status = "Normal termination not recorded"
    if len(sections) > 1:
        status += " · multiple-job log"
    return LogReport(artifact, ranked_properties(properties), tuple(tables), status,
                     tuple(normal_modes), tuple(optimization_frames), tuple(irc_paths), tuple(neb_paths), inputs,
                     tuple(criteria))
