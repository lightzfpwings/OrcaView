"""Shared desktop-format document loading and atomic command-line output."""

from collections import Counter
from dataclasses import replace
from pathlib import Path
import sys

from orcaview.application.document import MoleculeDocument
from orcaview.application.project import load_project
from orcaview.application.session import Session
from orcaview.application.structure_import import (
    OpenedStructure, OpenedTrajectory, PeriodicFile, open_file_format, read_structure_file,
)
from orcaview.core.models import CalculationSpec, Molecule
from orcaview.core.provenance import ArtifactRef, Provenance
from orcaview.gui.result_import import LogJobChoices, active_log_job, read_log_for_input, read_native_session
from orcaview.orca.log_report import LogReport
from orcaview.io.atomic_file import write_bytes


def choose_log_job(items, selector, label):
    items = tuple(items)
    if selector is None and len(items) == 1:
        return items[0]
    if selector is not None and str(selector).isdecimal():
        named = [item for item in items if label(item).casefold() == f"job {selector}"]
        if len(named) == 1:
            return named[0]
    for index, item in enumerate(items, 1):
        if selector is not None and str(selector).casefold() in (str(index), label(item).casefold()):
            return item
    options = ", ".join(f"{i} ({label(item) or 'single job'})" for i, item in enumerate(items, 1))
    raise ValueError("Select an available --log-job. Choices: " + (options or "none"))


def read_echoed_input(path, selector=None):
    from orcaview.orca.log_input import log_input_settings
    path = Path(path).expanduser().resolve()
    if path.suffix.lower() == ".json":
        report = load_project(path).log_report
        if report is None:
            raise ValueError("The project has no recorded ORCA input.")
        settings, source = report.input_settings, report.source
    else:
        raw = path.read_bytes()
        settings = log_input_settings(raw.decode("utf-8-sig", errors="replace"))
        source = ArtifactRef.from_bytes(raw, "orca-out", str(path))
    return choose_log_job(settings, selector, lambda item: item.job), source


def session_from_result_frame(session, number, calculation=None):
    from orcaview.application.result_frames import select_result_frame
    report = session.log_report
    if report is None:
        raise ValueError("This source has no trajectory or result frames.")
    selected = select_result_frame(report, number)
    molecule = selected.record.molecule
    same_job = bool(session.molecule.atoms) and active_log_job(session) == selected.job
    settings = report.settings_for_job(selected.job)
    if same_job and Counter(a.element for a in session.molecule.atoms) == Counter(a.element for a in molecule.atoms):
        molecule = replace(molecule, charge=session.molecule.charge, multiplicity=session.molecule.multiplicity)
    elif settings and settings.charge is not None and settings.multiplicity is not None:
        molecule = replace(molecule, charge=settings.charge, multiplicity=settings.multiplicity)
    else:
        try:
            molecule.validate()
        except ValueError:
            electrons = replace(molecule, charge=0).electron_count
            molecule = replace(molecule, charge=0, multiplicity=1 + electrons % 2)
    spec = session.calculation if same_job else (settings.calculation if settings else None)
    doc = MoleculeDocument.from_molecule(molecule, selected.provenance, source_unit=selected.record.source_unit)
    return Session.from_document(doc, calculation or spec or CalculationSpec(), "")


def load_session(path, *, finite=False, calculation=None, allow_trajectory=False, log_for_input=False,
                 frame=None, log_job=None, rdkit_record=None, optimize_3d=None):
    source = Path(path).expanduser().resolve()
    fmt = open_file_format(source)
    rdkit = fmt == "rdkit-json"
    if not rdkit and (rdkit_record is not None or optimize_3d is not None):
        raise ValueError("RDKit record and optimization options require an RDKit JSON file.")
    if frame is not None and (type(frame) is not int or frame < 1):
        raise ValueError("Frame numbers start at 1.")
    if log_job is not None and (fmt != "orca-output" or frame is not None):
        raise ValueError("--log-job selects a job from an ORCA output. Use --frame independently.")
    if fmt == "orcaview-project":
        session = load_project(source)
        return session_from_result_frame(session, frame, calculation) if frame is not None else session
    reader = read_structure_file
    if fmt == "orca-output":
        reader = read_log_for_input if log_for_input or log_job is not None else read_native_session
    result = (reader(source, rdkit_record=1 if rdkit_record is None else rdkit_record, optimize_3d=bool(optimize_3d))
              if rdkit else reader(source))
    if isinstance(result, PeriodicFile):
        if not finite:
            raise ValueError("This file declares periodicity. Use --finite to import a finite structure.")
        result = reader(source, result)
    if isinstance(result, OpenedStructure):
        if frame is not None and (fmt != "xyz" or frame != 1):
            raise ValueError("The requested frame is unavailable in this structure.")
        if log_job is not None:
            raise ValueError("This structure has no selectable ORCA input job.")
        return result.session(calculation or CalculationSpec())
    if isinstance(result, LogJobChoices):
        if log_job is not None:
            return choose_log_job(result.jobs, log_job, lambda job: job.settings.job).session(result.report)
        return result
    if isinstance(result, OpenedTrajectory):
        if frame is not None:
            if frame > len(result.frames):
                raise ValueError(f"Select a trajectory frame from 1 to {len(result.frames)}.")
            record = result.frames[frame - 1].record
            origin = Provenance("trajectory-frame", parents=(result.source, *record.auxiliary_sources),
                                parameters=(("trajectory_frame", str(frame)), ("unit_source", record.unit_source)))
            doc = MoleculeDocument.from_molecule(record.molecule, origin, source_unit=record.source_unit)
            return Session.from_document(doc, calculation or CalculationSpec(), "")
        if allow_trajectory:
            return result
        raise ValueError(f"This XYZ trajectory has {len(result.frames)} frames. Select one with --frame NUMBER "
                         "or open the trajectory with orcaview gui.")
    if isinstance(result, LogReport):
        origin = Provenance("orca-log-report", parents=(result.source,))
        doc = MoleculeDocument.from_molecule(Molecule(source.stem, ()), origin)
        settings = result.settings_for_job("")
        spec = settings.calculation if settings is not None else None
        session = Session.from_document(doc, calculation or spec or CalculationSpec(), str(source))
        session.log_report = result
        result = session
    if log_job is not None:
        choose_log_job(result.log_report.input_settings, log_job, lambda settings: settings.job)
        if not result.molecule.atoms:
            raise ValueError("The selected job has no verified geometry for a new task.")
    if frame is not None:
        return session_from_result_frame(result, frame, calculation)
    if calculation is not None:
        result.calculation = calculation
    return result


def check_output(input_path, output_path):
    if input_path is None or output_path is None or str(output_path) == "-":
        return
    first, second = Path(input_path), Path(output_path)
    if first.resolve() == second.resolve() or (first.exists() and second.exists() and first.samefile(second)):
        raise ValueError("Choose an output path distinct from the input file.")


def check_project_output(input_path, output_path, *, allow_in_place=False):
    if (allow_in_place and input_path and output_path and input_path.resolve() == output_path.resolve()
            and open_file_format(input_path) == "orcaview-project"):
        return
    check_output(input_path, output_path)


def write_text(path, text):
    if path is None or str(path) == "-":
        sys.stdout.write(text)
    else:
        write_bytes(path, text.encode("utf-8"))
