"""Read independent result files for the workspace without calling Qt."""

from collections import Counter
from dataclasses import asdict, dataclass, replace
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
from orcaview.orca._native_output import reported_geometry
from orcaview.orca.irc_trajectories import attach_irc_trajectories
from orcaview.orca.neb_trajectories import attach_neb_trajectories
from orcaview.orca.optimization_trajectories import attach_optimization_trajectories
from orcaview.orca.populations import population_columns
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


def _read_log_report(path, lines, artifact, sections):
    report = parse_log_report(lines, artifact, sections=sections)
    return replace(report,
                   optimization_frames=attach_optimization_trajectories(path, lines, report, sections=sections),
                   irc_paths=attach_irc_trajectories(path, report.irc_paths),
                   neb_paths=attach_neb_trajectories(path, report.neb_paths, lines))


def read_native_session(path: Path, confirmation=None):
    """Open the chosen file as a project if geometry is verified, otherwise as a log-only report."""
    path = path.resolve()
    if confirmation is None:
        if not path.is_file():
            raise OSError(tr("Select a readable regular file"))
        raw = path.read_bytes()
    else:
        raw = confirmation.raw
    periodic = re.search(rb"(?im)^\s*(?:periodic boundary conditions?|pbc)\s*[.:=]*\s*(?:true|on|yes|enabled|3d|2d|1d)\b", raw)
    if periodic and confirmation is None:
        return PeriodicFile(raw)
    if periodic:
        geometry = reported_geometry(raw.decode("utf-8-sig"))
        if geometry is None:
            raise ValueError(tr("No Cartesian coordinates could be identified in the log to display a finite structure."))
        atoms, charge, mult, _ = geometry
        mol = Molecule(path.stem, atoms, charge=charge, multiplicity=mult)
        return OpenedStructure(StructureRecord(mol, removed_periodicity=True),
                               ArtifactRef.from_bytes(raw, "orca-out", str(path)))
    inspection = inspect_orca_bytes(path, raw)
    text = raw.decode("utf-8-sig")
    lines = text.splitlines()
    sections = job_sections(lines)
    report = _read_log_report(path, lines, inspection.artifact, sections)
    if inspection.importable:
        result = commit_orca_output(inspection)
        document, frame = result.document, result.frame
        line = inspection.evidence.geometry_line
    else:
        single = len(sections) == 1 and all(issue.code != "multiple_jobs" for issue in inspection.issues)
        geometry = reported_geometry(text) if single else None
        if geometry is None:
            if report.properties or report.spectra or report.irc_paths or report.neb_paths or report.input_settings:
                return report
            raise OrcaImportError(inspection.issues)
        atoms, charge, mult, line = geometry
        molecule = Molecule(path.stem, atoms, charge=charge, multiplicity=mult)
        origin = Provenance("orca-log-geometry", parents=(report.source,), parameters=(("geometry_line", str(line)),))
        document = MoleculeDocument.from_molecule(molecule, origin)
        frame = document.add_frame(document.head.ref, f"orca-out:{report.source.sha256}:{line}",
                                   molecule, document.head.atom_ids, origin)
    _add_populations(lines, report.source, document, frame, line)
    settings = report.settings_for_job("")
    spec = settings.calculation if settings is not None else None
    session = Session.from_document(document, spec or CalculationSpec(), str(path))
    session.log_report = report
    return session


@dataclass(frozen=True)
class SummaryView:
    text: str
    report: LogReport


def read_summary_view(path, job):
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError(tr("The summary reader supports output files up to 64 MB."))
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig", errors="replace")
    result = parse_output(text, job)
    fields = json.dumps(asdict(result), ensure_ascii=False, indent=2)
    summary = tr("Source: {path}\nJob type: {job}\nSeparate import, not linked to the current structure.", path=path, job=job) + "\n\n" + fields
    source = path.resolve()
    lines = text.splitlines()
    report = _read_log_report(source, lines, ArtifactRef.from_bytes(raw, "orca-out", str(source)), job_sections(lines))
    return SummaryView(summary, report)
