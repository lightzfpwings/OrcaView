"""Atomic project snapshots, with side-by-side migration of schema 1 documents."""

from dataclasses import asdict
import json
import os
from pathlib import Path
import tempfile

from orcaview import (
    ADVANCED_PROJECT_SCHEMA_VERSION, DOCUMENT_PROJECT_SCHEMA_VERSION, LEGACY_PROJECT_SCHEMA_VERSION,
    BLOCK_PROJECT_SCHEMA_VERSION, BOND_STYLE_PROJECT_SCHEMA_VERSION, EMPTY_DRAFT_PROJECT_SCHEMA_VERSION,
    HYDROGEN_BOND_PROJECT_SCHEMA_VERSION, INPUT_TEXT_PROJECT_SCHEMA_VERSION, LOG_REPORT_PROJECT_SCHEMA_VERSION,
    IRC_PATHS_PROJECT_SCHEMA_VERSION, NEB_PATHS_PROJECT_SCHEMA_VERSION, LOG_INPUT_PROJECT_SCHEMA_VERSION,
    NORMAL_MODES_PROJECT_SCHEMA_VERSION, OPT_CONVERGENCE_PROJECT_SCHEMA_VERSION,
    OPTIMIZATION_FRAMES_PROJECT_SCHEMA_VERSION, OPTIMIZATION_CRITERIA_PROJECT_SCHEMA_VERSION,
    SKETCH_PROJECT_SCHEMA_VERSION, TOPOLOGY_PROJECT_SCHEMA_VERSION, TS_FREQUENCY_PROJECT_SCHEMA_VERSION, __version__,
    SOLVATION_PROJECT_SCHEMA_VERSION, STATE_PROJECT_SCHEMA_VERSION,
)
from orcaview.core.methods import PATH_JOBS
from orcaview.core.provenance import ArtifactRef
from orcaview.core.snapshots import GeometryRef
from orcaview.orca.input import render_input
from ._project_format import (
    check_fields, has_advanced_settings, has_calculation_parameters, needs_frequency_schema, needs_optimization_schema,
    read_calculation, read_document, read_log_report, read_molecule, trim_molecule_fields, write_calculation,
)
from .session import Session


def _validate_project_head(molecule, spec, version):
    if version >= EMPTY_DRAFT_PROJECT_SCHEMA_VERSION and not molecule.atoms:
        # Snapshot creation validates the draft topology, charge and multiplicity.
        # A draft has no ORCA input to generate.
        return
    if version >= STATE_PROJECT_SCHEMA_VERSION:
        render_input(molecule, spec)
    else:
        molecule.validate()


def _payload(session, target):
    spec = session.calculation
    spec.validate()
    if not isinstance(session.source_path, str):
        raise ValueError("The project source path must be a string")
    document = session.tracked_document
    records = document.records() if document is not None else None
    molecules = [s.molecule for s in records[0]] if records is not None else [session.molecule]
    report = session.log_report
    if report is not None and report.optimization_criteria:
        version = OPTIMIZATION_CRITERIA_PROJECT_SCHEMA_VERSION
    elif needs_frequency_schema(spec) or (report is not None and any(
            item.calculation is not None and needs_frequency_schema(item.calculation) for item in report.input_settings)):
        version = TS_FREQUENCY_PROJECT_SCHEMA_VERSION
    elif report is not None and report.input_settings:
        version = LOG_INPUT_PROJECT_SCHEMA_VERSION
    elif report is not None and (report.neb_paths or any(frame.trajectory_source for frame in report.optimization_frames)):
        version = NEB_PATHS_PROJECT_SCHEMA_VERSION
    elif report is not None and report.irc_paths:
        version = IRC_PATHS_PROJECT_SCHEMA_VERSION
    elif session.log_report is not None and session.log_report.optimization_frames:
        version = OPTIMIZATION_FRAMES_PROJECT_SCHEMA_VERSION
    elif needs_optimization_schema(spec):
        version = OPT_CONVERGENCE_PROJECT_SCHEMA_VERSION
    elif session.log_report is not None and session.log_report.normal_modes:
        version = NORMAL_MODES_PROJECT_SCHEMA_VERSION
    elif any(not bond.is_covalent for molecule in molecules for bond in molecule.bonds):
        version = HYDROGEN_BOND_PROJECT_SCHEMA_VERSION
    elif spec.input_comments or spec.scf_convergence != "Auto":
        version = INPUT_TEXT_PROJECT_SCHEMA_VERSION
    elif records is not None and any(s.sketch_xy is not None for s in records[0]):
        version = SKETCH_PROJECT_SCHEMA_VERSION
    elif any(not molecule.atoms for molecule in molecules):
        version = EMPTY_DRAFT_PROJECT_SCHEMA_VERSION
    elif any(b.style != "plain" for molecule in molecules for b in molecule.bonds):
        version = BOND_STYLE_PROJECT_SCHEMA_VERSION
    elif any(m.bonds_explicit for m in molecules):
        version = TOPOLOGY_PROJECT_SCHEMA_VERSION
    elif session.log_report is not None:
        version = LOG_REPORT_PROJECT_SCHEMA_VERSION
    elif spec.solvation_model != "Gas" or spec.job_type in PATH_JOBS:
        version = SOLVATION_PROJECT_SCHEMA_VERSION
    elif spec.block_options:
        version = BLOCK_PROJECT_SCHEMA_VERSION
    elif has_advanced_settings(spec):
        version = ADVANCED_PROJECT_SCHEMA_VERSION
    elif has_calculation_parameters(spec):
        version = STATE_PROJECT_SCHEMA_VERSION
    elif document is not None:
        version = DOCUMENT_PROJECT_SCHEMA_VERSION
    else:
        version = LEGACY_PROJECT_SCHEMA_VERSION
    if (version != LEGACY_PROJECT_SCHEMA_VERSION and session.legacy_project_path is not None
            and target.resolve() == session.legacy_project_path):
        raise ValueError("Save to a new location during migration to preserve the schema 1 project")

    payload = {"schema_version": version, "software_version": __version__, "source_path": session.source_path,
               "calculation": write_calculation(spec, version)}
    if version == LEGACY_PROJECT_SCHEMA_VERSION:
        session.molecule.validate()
        payload["molecule"] = asdict(session.molecule)
        trim_molecule_fields(payload["molecule"], version)
    else:
        if document is None:
            # Reject an invalid first parameterized save before allocating document IDs.
            _validate_project_head(session.molecule, spec, version)
            snapshots, datasets = session.document.records()
        else:
            snapshots, datasets = records
            head = next(s for s in reversed(snapshots) if s.ref.frame_id is None)
            _validate_project_head(head.molecule, spec, version)
        payload.update(
            contract_version=GeometryRef.contract_version,
            document={"coordinate_unit": "angstrom", "snapshots": [asdict(s) for s in snapshots],
                      "datasets": [asdict(d) for d in datasets]},
        )
        for snapshot in payload["document"]["snapshots"]:
            trim_molecule_fields(snapshot["molecule"], version)
            if version < SKETCH_PROJECT_SCHEMA_VERSION:
                del snapshot["sketch_xy"]
        if version >= TOPOLOGY_PROJECT_SCHEMA_VERSION:
            payload["log_report"] = None
        if session.log_report is not None:
            if session.document.artifact(session.log_report.source.artifact_id) != session.log_report.source:
                raise ValueError("The log and structure sources do not match")
            payload["log_report"] = asdict(session.log_report)
            if version < OPTIMIZATION_CRITERIA_PROJECT_SCHEMA_VERSION:
                del payload["log_report"]["optimization_criteria"]
            if version < LOG_INPUT_PROJECT_SCHEMA_VERSION:
                del payload["log_report"]["input_settings"]
            else:
                for item, settings in zip(payload["log_report"]["input_settings"], report.input_settings):
                    if settings.calculation is not None:
                        item["calculation"] = write_calculation(settings.calculation, version)
            if version < NORMAL_MODES_PROJECT_SCHEMA_VERSION:
                del payload["log_report"]["normal_modes"]
            if version < OPTIMIZATION_FRAMES_PROJECT_SCHEMA_VERSION:
                del payload["log_report"]["optimization_frames"]
            if version < IRC_PATHS_PROJECT_SCHEMA_VERSION:
                del payload["log_report"]["irc_paths"]
            if version < NEB_PATHS_PROJECT_SCHEMA_VERSION:
                del payload["log_report"]["neb_paths"]
                for frame in payload["log_report"].get("optimization_frames", ()):
                    del frame["trajectory_source"]
                    del frame["trajectory_frame"]
    return payload


def _write(session, path, *, replace):
    target = Path(path)
    payload = _payload(session, target)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=str(target.parent),
                                         prefix=".orcaview-", suffix=".tmp", delete=False) as stream:
            temporary = stream.name
            json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary, target)
            temporary = None
        else:
            # Atomically create only if the migration destination is still unused.
            os.link(temporary, target)
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)


def save_project(session: Session, path: Path) -> None:
    """Write the earliest schema that represents the selected method and settings."""
    _write(session, path, replace=True)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"The project contains a duplicate field: {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"The project contains a nonfinite value: {value}")


def load_project(path: Path) -> Session:
    """Load without following path hints, regenerating IDs or changing the source file."""
    source = Path(path).resolve()
    raw = source.read_bytes()
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
    if not isinstance(data, dict):
        raise ValueError("The project root must be an object")
    version = data.get("schema_version")
    if type(version) is not int or version not in (
            LEGACY_PROJECT_SCHEMA_VERSION, DOCUMENT_PROJECT_SCHEMA_VERSION,
            STATE_PROJECT_SCHEMA_VERSION, ADVANCED_PROJECT_SCHEMA_VERSION, BLOCK_PROJECT_SCHEMA_VERSION,
            SOLVATION_PROJECT_SCHEMA_VERSION, LOG_REPORT_PROJECT_SCHEMA_VERSION, TOPOLOGY_PROJECT_SCHEMA_VERSION,
            BOND_STYLE_PROJECT_SCHEMA_VERSION, EMPTY_DRAFT_PROJECT_SCHEMA_VERSION, SKETCH_PROJECT_SCHEMA_VERSION,
            INPUT_TEXT_PROJECT_SCHEMA_VERSION, HYDROGEN_BOND_PROJECT_SCHEMA_VERSION, NORMAL_MODES_PROJECT_SCHEMA_VERSION,
            OPT_CONVERGENCE_PROJECT_SCHEMA_VERSION, OPTIMIZATION_FRAMES_PROJECT_SCHEMA_VERSION,
            IRC_PATHS_PROJECT_SCHEMA_VERSION, NEB_PATHS_PROJECT_SCHEMA_VERSION, LOG_INPUT_PROJECT_SCHEMA_VERSION,
            TS_FREQUENCY_PROJECT_SCHEMA_VERSION, OPTIMIZATION_CRITERIA_PROJECT_SCHEMA_VERSION):
        raise ValueError("Unsupported project version. Migrate the project explicitly")
    common = {"schema_version", "software_version", "calculation", "source_path"}
    extra = {"molecule"} if version == LEGACY_PROJECT_SCHEMA_VERSION else {"contract_version", "document"}
    if version >= LOG_REPORT_PROJECT_SCHEMA_VERSION:
        extra.add("log_report")
    check_fields(data, common | extra, "Project")
    if not isinstance(data["software_version"], str) or not isinstance(data["source_path"], str):
        raise ValueError("The software version and source path must be strings")
    spec = read_calculation(data["calculation"], version)
    if version == LEGACY_PROJECT_SCHEMA_VERSION:
        molecule = read_molecule(data["molecule"], version)
        molecule.validate()
        artifact = ArtifactRef.from_bytes(raw, "orcaview.schema1", str(source))
        return Session.from_schema1(molecule, spec, data["source_path"], artifact, data["software_version"])
    if type(data["contract_version"]) is not int or data["contract_version"] != GeometryRef.contract_version:
        raise ValueError("Unsupported public contract version")
    document = read_document(data["document"], version)
    _validate_project_head(document.head.molecule, spec, version)
    session = Session.from_document(document, spec, data["source_path"])
    if version == LOG_REPORT_PROJECT_SCHEMA_VERSION or data.get("log_report") is not None:
        report = read_log_report(data["log_report"], version)
        if document.artifact(report.source.artifact_id) != report.source:
            raise ValueError("The log and structure sources do not match")
        session.log_report = report
    return session


def migrate_project(source: Path, destination: Path) -> Session:
    """Promote a legacy file to schema 2, keeping both the original and any existing destination."""
    session = load_project(source)
    if session.legacy_project_path is None:
        raise ValueError("Migration requires a schema 1 source project")
    _ = session.document  # Allocate IDs once before choosing the schema 2 wire format.
    _write(session, destination, replace=False)
    return session
