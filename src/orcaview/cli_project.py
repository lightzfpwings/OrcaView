"""Batch project import, input generation and local ORCA execution."""

from dataclasses import replace
import json
from pathlib import Path
import sys

from orcaview.application.project import migrate_project, save_project
from orcaview.application.session import Session
from orcaview.cli_execution import run_attempt, show_attempts
from orcaview.cli_calculation import calculation_flags, configure
from orcaview.cli_io import check_output, load_session, read_echoed_input, write_bytes, write_text
from orcaview.gui.result_import import active_log_job
from orcaview.core.models import Atom, Molecule
from orcaview.io.xyz import write_xyz


def register(sub):
    resources = sub.add_parser("resources", help="Show new-job defaults and the recommendation for this host in JSON")
    resources.set_defaults(handler=_resources)
    preview = sub.add_parser("preview", help="Generate ORCA input from a structure or saved project")
    preview.add_argument("input", nargs="?", type=Path, help="Default: built-in water")
    preview.add_argument("-o", "--output", type=Path, help="Write UTF-8 input instead of stdout")
    preview.add_argument("--finite", action="store_true")
    calculation_flags(preview)
    preview.set_defaults(handler=_preview)
    project = sub.add_parser("project", help="Import, create, configure or convert a project (or export XYZ)")
    source = project.add_mutually_exclusive_group()
    source.add_argument("input", nargs="?", type=Path)
    source.add_argument("--new", choices=("empty", "carbon", "water"))
    source.add_argument("--demo", choices=("m1", "m6"), help="Built-in synthetic example")
    project.add_argument("-o", "--output", required=True, type=Path)
    project.add_argument("--finite", action="store_true")
    project.add_argument("--format", choices=("project", "xyz"), help="Inferred from output extension by default")
    calculation_flags(project)
    project.set_defaults(handler=_project)
    migrate = sub.add_parser("migrate", help="Migrate a schema 1 project to a new side-by-side project")
    migrate.add_argument("source", type=Path)
    migrate.add_argument("destination", type=Path)
    migrate.set_defaults(handler=_migrate)
    native = sub.add_parser("native-input", help="Read or write independent UTF-8 ORCA input, preserving exact line endings")
    native.add_argument("input", nargs="?", default="-", help="Read a .inp file or '-' for standard input")
    native.add_argument("-o", "--output", default="-", help="Write a .inp file or '-' for standard output")
    native.add_argument("--from-log", action="store_true", help="Extract the echoed native input from an ORCA log or saved report")
    native.add_argument("--log-job", help="Select an echoed input by number or job label")
    native.set_defaults(handler=_native_input)
    run = sub.add_parser("run", help="Execute a frozen input with an explicitly selected local ORCA")
    run.add_argument("input", type=Path)
    run.add_argument("--orca", required=True, type=Path, help="Absolute path to the ORCA executable")
    run.add_argument("--workdir", required=True, type=Path, help="Directory for isolated attempts and their logs")
    run.add_argument("--timeout", type=float, help="Execution timeout in seconds")
    run.add_argument("--finite", action="store_true")
    run.add_argument("--external-xyz", type=Path)
    run.add_argument("--initial-gbw", type=Path)
    calculation_flags(run)
    run.add_argument("--native", action="store_true", help="Run the verbatim input deck or echoed ORCA job")
    run.add_argument("--companion", type=Path, action="append", default=[], help="Stage a native input dependency by basename (repeatable)")
    run.set_defaults(handler=run_attempt)
    attempts = sub.add_parser("attempts", help="Read recorded execution statuses from a local workspace")
    attempts.add_argument("workdir", type=Path)
    select = attempts.add_mutually_exclusive_group()
    select.add_argument("--id", help="Show only this attempt")
    select.add_argument("--cancel", metavar="ID", help="Request cancellation from the live CLI running this attempt")
    attempts.add_argument("--artifacts", action="store_true", help="Include relative file names and byte sizes")
    attempts.set_defaults(handler=show_attempts)
    for command in (preview, project, run):
        select = command.add_mutually_exclusive_group()
        select.add_argument("--frame", type=int, help="Use a one-based XYZ trajectory or results frame for a new task")
        select.add_argument("--log-job", help="Continue an ORCA output job by its number or recorded label")


def _resources(args):
    from orcaview.core.resource_defaults import TARGET_CORES, TARGET_MAXCORE_MB, detect_resources
    host = detect_resources()
    cores, maxcore = host.recommend()
    print(json.dumps({"cpu_limit": host.cpu_limit, "available_memory_mb": host.memory_mb,
                      "target": {"cores": TARGET_CORES, "maxcore_mb": TARGET_MAXCORE_MB},
                      "recommended": {"cores": cores, "maxcore_mb": maxcore, "total_mb": cores * maxcore}},
                     indent=2))
    return 0


def _job_session(args):
    session = _base_session(args)
    if args.edit_input is not None:
        if args.edit_input == "-":
            text = sys.stdin.read()
        else:
            path = Path(args.edit_input)
            check_output(path, getattr(args, "output", None))
            text = path.read_text(encoding="utf-8-sig")
        session.apply_input_preview(text)
    elif args.input and not args.reset_calculation:
        origin = session.document.head.provenance
        if origin.kind == "import" and origin.parents and origin.parents[0].format == "orca-input":
            from orcaview.application.structure_import import open_file_format
            if open_file_format(args.input) != "orcaview-project":
                session.apply_input_preview(args.input.read_text(encoding="utf-8-sig"))
    return session


def _base_session(args):
    if not args.input and (args.frame is not None or args.log_job is not None):
        raise ValueError("Select an input source when choosing a frame or log job.")
    if getattr(args, "demo", None) == "m6":
        from orcaview.gui.result_demo import build_result_demo
        session, _ = build_result_demo()
        return session
    if getattr(args, "demo", None) == "m1":
        from orcaview.gui.foundation_demo import build_foundation_demo
        return build_foundation_demo()
    if args.input:
        return load_session(args.input, finite=args.finite, frame=args.frame, log_job=args.log_job)
    if getattr(args, "new", "water") == "water":
        return Session()
    atoms = (Atom("C", 0., 0., 0.),) if args.new == "carbon" else ()
    return Session(molecule=Molecule("New molecule", atoms, bonds_explicit=True))


def _preview(args):
    check_output(args.input, args.output)
    session = _job_session(args)
    spec, charge, multiplicity = configure(session, args)
    text = session.apply_settings(spec, charge, multiplicity)
    settings = _native_settings(session, args)
    if settings is not None:
        from orcaview.orca.log_input import native_continuation_input
        text = native_continuation_input(settings, session.molecule, calculation=spec)
        if text is None:
            raise ValueError("Cannot combine the native directives with these edits. Export the source using "
                             "native-input --from-log, or use --reset-calculation for a new setup.")
    write_text(args.output, text)
    return 0


def _native_settings(session, args):
    if session.log_report and not args.reset_calculation and args.edit_input is None:
        settings = session.log_report.settings_for_job(active_log_job(session))
        if settings is not None and settings.needs_native_input:
            return settings


def _project(args):
    format_name = args.format or ("xyz" if args.output.suffix.lower() == ".xyz" else "project")
    if not (args.frame is None and args.input and args.input.suffix.lower() == ".json" and format_name == "project"
            and args.input.resolve() == args.output.resolve()):
        check_output(args.input, args.output)
    session = _job_session(args)
    spec, charge, multiplicity = configure(session, args)
    if (session.calculation, session.molecule.charge, session.molecule.multiplicity) != (spec, charge, multiplicity):
        if session.molecule.atoms:
            session.apply_settings(spec, charge, multiplicity)
        else:
            spec.validate()
            session.molecule = replace(session.molecule, charge=charge, multiplicity=multiplicity)
            session.calculation = spec
    if format_name == "xyz":
        write_text(args.output, write_xyz(session.molecule))
    else:
        if str(args.output) == "-":
            raise ValueError("Provide a file path for the project.")
        save_project(session, args.output)
    return 0


def _migrate(args):
    migrate_project(args.source, args.destination)
    return 0


def _native_input(args):
    check_output(None if args.input == "-" else args.input, args.output)
    if args.from_log:
        if args.input == "-":
            raise ValueError("Provide the path to an ORCA output or saved report.")
        settings, _ = read_echoed_input(args.input, args.log_job)
        write_text(args.output, settings.input_text)
        return 0
    if args.log_job is not None:
        raise ValueError("--log-job requires --from-log.")
    raw = sys.stdin.buffer.read() if args.input == "-" else Path(args.input).read_bytes()
    raw.decode("utf-8")
    if args.output == "-":
        sys.stdout.buffer.write(raw)
    else:
        write_bytes(args.output, raw)
    return 0
