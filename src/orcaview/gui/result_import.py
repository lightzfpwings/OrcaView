"""Read independent result files for the workspace without calling Qt."""

from collections import Counter
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import re

from orcaview.i18n import tr

from orcaview.application.document import MoleculeDocument
from orcaview.application.session import Session
from orcaview.application.structure_import import OpenedStructure, PeriodicFile
from orcaview.core.models import CalculationSpec, Molecule
from orcaview.core.provenance import ArtifactRef, Provenance
from orcaview.core.results import DatasetAxis, ResultDataset
from orcaview.io.structure_record import StructureRecord
from orcaview.orca._output_geometry import reported_geometry
from orcaview.orca.irc_trajectories import attach_irc_trajectories
from orcaview.orca.neb_trajectories import attach_neb_trajectories
from orcaview.orca.optimization_trajectories import attach_optimization_trajectories
from orcaview.orca.populations import population_columns
from orcaview.orca.log_input import LogInputSettings
from orcaview.orca.log_progress import checked_rows
from orcaview.orca.log_report import LogReport, parse_log_report
from orcaview.orca.log_sections import job_sections
from orcaview.orca.output import parse_output
from orcaview.results import OrcaImportError, commit_orca_output
from orcaview.results.orca_native import inspect_orca_bytes


def _add_populations(lines, source, document, frame, geometry_line):
    existing = set()
    for dataset in document.records()[1]:
        if dataset.geometry == frame.ref and dataset.values is not None:
            locations = dict(dataset.provenance.parameters)
            existing.add((dataset.kind, locations.get("population_line") or locations.get("mulliken_line")))
    columns = population_columns(lines, geometry_line, frame.molecule)
    counts = Counter(column.kind for column in columns)
    axis = (DatasetAxis("atom", frame.atom_ids),)
    for column in columns:
        if (column.kind, str(column.line)) in existing:
            continue
        loc = (("population_line", str(column.line)), *column.parameters)
        if counts[column.kind] > 1:
            loc += (("population_series", f"Line {column.line}"),)
        origin = Provenance("orca-native-import", "orcaview.orca.population", "1", (source,), loc)
        unit = "1" if column.kind.endswith("-spin") else "e"
        document.add_dataset(ResultDataset(column.kind, frame.ref, origin, "float64", (len(column.values),),
                                           unit, column.values, axis, method=column.method))


def _read_log_report(path, lines, artifact, sections, progress=None):
    report = parse_log_report(lines, artifact, sections=sections, progress=progress)
    if progress:
        progress.update("Reading trajectory files", 84)
    frames = attach_optimization_trajectories(path, lines, report, sections=sections)
    if progress:
        progress.check()
    irc = attach_irc_trajectories(path, report.irc_paths)
    if progress:
        progress.check()
    neb = attach_neb_trajectories(path, report.neb_paths, lines)
    if (frames, irc, neb) == (report.optimization_frames, report.irc_paths, report.neb_paths):
        return report
    return replace(report, optimization_frames=frames, irc_paths=irc, neb_paths=neb)


@dataclass(frozen=True)
class LogInputJob:
    settings: LogInputSettings
    molecule: Molecule
    geometry_line: int

    def session(self, report):
        origin = Provenance("orca-log-job", parents=(report.source,), parameters=(
            ("job", self.settings.job), ("input_line", str(self.settings.line)),
            ("geometry_line", str(self.geometry_line))))
        doc = MoleculeDocument.from_molecule(self.molecule, origin)
        session = Session.from_document(doc, self.settings.calculation or CalculationSpec(), report.source.path_hint)
        session.log_report = report
        return session


@dataclass(frozen=True)
class LogJobChoices:
    report: LogReport
    jobs: tuple


def active_log_job(session):
    if session.log_report is None:
        return ""
    origin = session.document.records()[0][0].provenance
    return dict(origin.parameters).get("job", "") if origin.kind == "orca-log-job" else ""


def _last_optimization_frame(frames, start, end):
    return max((frame for frame in frames if start < frame.energy_line <= end),
               key=lambda frame: frame.energy_line, default=None)


def _last_optimization_geometry(report, start, end, settings):
    if settings is None or settings.charge is None or settings.multiplicity is None:
        return None
    # A completed optimization step is usable even when the run stopped before the stationary point.
    frames = (f for f in report.optimization_frames if f.geometry_line is not None and start < f.geometry_line)
    latest = _last_optimization_frame(frames, start, end)
    if latest is not None:
        return latest.atoms, settings.charge, settings.multiplicity, latest.geometry_line - start


def _input_jobs(path, lines, sections, report):
    jobs = []
    for start, end in sections:
        entries = [item for item in report.input_settings if start < item.line <= end]
        if len(entries) != 1:
            continue
        settings, = entries
        if report.settings_for_job(settings.job) is None:
            continue
        geometry = reported_geometry("\n".join(lines[start:end])) or _last_optimization_geometry(
            report, start, end, settings)
        if geometry is not None:
            atoms, charge, mult, line = geometry
            molecule = Molecule(path.stem, atoms, charge=charge, multiplicity=mult)
            molecule.validate()
            jobs.append(LogInputJob(settings, molecule, start + line))
    return tuple(jobs)


def read_log_for_input(path, confirmation=None, expected_digest=None, *, progress=None):
    return read_native_session(path, confirmation, for_input=True, expected_digest=expected_digest, progress=progress)


def read_native_session(path: Path, confirmation=None, *, for_input=False, expected_digest=None, progress=None):
    """Open the chosen file as a project if geometry is verified, otherwise as a log-only report."""
    path = path.resolve()
    if confirmation is None:
        if not path.is_file():
            raise OSError(tr("Select a readable regular file"))
        raw = progress.read(path) if progress else path.read_bytes()
    else:
        raw = confirmation.raw
    if expected_digest is not None and sha256(raw).hexdigest() != expected_digest:
        raise ValueError(tr("The log has changed. Open it again to use the new file."))
    check = progress.check if progress else None
    if progress:
        progress.update("Inspecting output", 26)
    text = raw.decode("utf-8-sig")
    lines = text.splitlines()
    flag = re.compile(r"\s*(?:periodic boundary conditions?|pbc)\s*[.:=]*\s*(?:true|on|yes|enabled|3d|2d|1d)\b", re.I)
    periodic = any(flag.match(line) for line in checked_rows(lines, check))
    if periodic and confirmation is None:
        return PeriodicFile(raw)
    if periodic:
        geometry = reported_geometry(text)
        if geometry is None:
            raise ValueError(tr("No Cartesian coordinates could be identified in the log to display a finite structure."))
        atoms, charge, mult, _ = geometry
        mol = Molecule(path.stem, atoms, charge=charge, multiplicity=mult)
        source = ArtifactRef.from_bytes(raw, "orca-out", str(path))
        opened = OpenedStructure(StructureRecord(mol, removed_periodicity=True), source)
        if for_input:
            report = parse_log_report(lines, source, progress=progress)
            settings = report.settings_for_job("")
            session = opened.session(settings.calculation if settings and settings.calculation else CalculationSpec())
            session.log_report = LogReport(source, (), (), report.status, input_settings=report.input_settings)
            return session
        return opened
    inspection = inspect_orca_bytes(path, raw, check=check)
    if progress:
        progress.update("Locating calculation steps", 38)
    sections = job_sections(lines, check)
    report = _read_log_report(path, lines, inspection.artifact, sections, progress)
    if progress:
        progress.update("Building results", 91)
    settings = report.settings_for_job("")
    optimization = None
    if inspection.importable:
        result = commit_orca_output(inspection, progress=progress)
        document, frame = result.document, result.frame
        line = inspection.evidence.geometry_line
    else:
        single = len(sections) == 1 and all(issue.code != "multiple_jobs" for issue in inspection.issues)
        geometry = None
        if single:
            state = inspection.evidence.charge, inspection.evidence.multiplicity
            if None in state and settings is not None:
                state = settings.charge, settings.multiplicity
            if None not in state:
                optimization = _last_optimization_frame(report.optimization_frames, 0, len(lines))
            geometry = ((optimization.atoms, *state, optimization.geometry_line) if optimization is not None
                        else reported_geometry(text))
        elif for_input and len(sections) > 1:
            jobs = _input_jobs(path, lines, sections, report)
            if jobs:
                return LogJobChoices(report, jobs)
        if geometry is None:
            if report.properties or report.spectra or report.irc_paths or report.neb_paths or report.input_settings:
                return report
            raise OrcaImportError(inspection.issues)
        atoms, charge, mult, line = geometry
        molecule = Molecule(path.stem, atoms, charge=charge, multiplicity=mult)
        parents = (report.source,)
        if line is None:
            parents += (optimization.trajectory_source,)
            location = ("trajectory_frame", str(optimization.trajectory_frame))
        else:
            location = ("geometry_line", str(line))
        parameters = (location,)
        frame_line = line
        if optimization is not None:
            parameters += (("energy_line", str(optimization.energy_line)),)
            frame_line = frame_line or optimization.energy_line
        origin = Provenance("orca-log-geometry", parents=parents, parameters=parameters)
        document = MoleculeDocument.from_molecule(molecule, origin)
        frame = document.add_frame(document.head.ref, f"orca-out:{report.source.sha256}:{frame_line}",
                                   molecule, document.head.atom_ids, origin)
    if optimization is not None:
        energy = next(p for p in report.properties if p.line == optimization.energy_line
                      and p.label == "Final single-point energy")
        quality = ("orca-final-single-point-energy",)
        if "Wavefunction not fully converged" in energy.context:
            quality += ("wavefunction-not-fully-converged",)
        document.add_dataset(ResultDataset("energy", frame.ref, frame.provenance, "float64", (), "hartree",
                                           (energy.value,), quality=quality))
    if line is not None:
        if progress:
            progress.update("Building results", 97)
        _add_populations(lines, report.source, document, frame, line)
    spec = settings.calculation if settings is not None else None
    session = Session.from_document(document, spec or CalculationSpec(), str(path))
    session.log_report = report
    return session


@dataclass(frozen=True)
class SummaryView:
    text: str
    report: LogReport


def read_summary_view(path, job, *, progress=None):
    raw = progress.read(path) if progress else path.read_bytes()
    check = progress.check if progress else None
    if progress:
        progress.update("Inspecting output", 26)
    text = raw.decode("utf-8-sig", errors="replace")
    result = parse_output(text, job, check=check)
    fields = json.dumps(asdict(result), ensure_ascii=False, indent=2)
    summary = tr("Source: {path}\nJob type: {job}\nSeparate import, not linked to the current structure.", path=path, job=job) + "\n\n" + fields
    source = path.resolve()
    lines = text.splitlines()
    report = _read_log_report(source, lines, ArtifactRef.from_bytes(raw, "orca-out", str(source)),
                              job_sections(lines, check), progress)
    return SummaryView(summary, report)
