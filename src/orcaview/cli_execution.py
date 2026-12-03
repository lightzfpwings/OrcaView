"""Freeze a structured calculation or native ORCA deck, supervise the attempt and inspect its evidence."""

from dataclasses import asdict, fields
import json

from orcaview.cli_calculation import configure
from orcaview.cli_import_options import rdkit_options
from orcaview.cli_io import read_echoed_input
from orcaview.core.models import CalculationSpec
from orcaview.core.provenance import ArtifactRef
from orcaview.core.tasks import ResourceBudget
from orcaview.orca.native_snapshot import NativeCompanion, NativeInputSnapshot


def _native_input(args):
    controls = {f.name for f in fields(CalculationSpec)} - {"cores", "maxcore_mb"}
    controls.update(("charge", "multiplicity"))
    if (any(hasattr(args, key) for key in controls) or args.overrides or args.reset_calculation
            or args.clear_blocks or args.edit_input is not None or args.frame is not None or args.finite):
        raise ValueError("--native preserves the deck. Edit the input file directly to change its calculation.")
    path = args.input.expanduser().resolve()
    origin = ()
    if path.suffix.lower() in (".out", ".log", ".json"):
        settings, source = read_echoed_input(path, args.log_job)
        raw = settings.input_text.encode("utf-8")
        origin, name = (settings.job, settings.line), "job.inp"
    else:
        if args.log_job is not None:
            raise ValueError("--log-job requires a log or project with recorded input.")
        raw = path.read_bytes()
        source = ArtifactRef.from_bytes(raw, "orca-input", str(path))
        name = path.name if path.suffix.lower() == ".inp" else "job.inp"
    companions = []
    for companion in (*args.companion, args.external_xyz, args.initial_gbw):
        if companion is not None:
            if not companion.is_file():
                raise ValueError(f"Native companion is missing or not a regular file: {companion}")
            companions.append(NativeCompanion(companion.name, companion.read_bytes()))
    snapshot = NativeInputSnapshot(name, raw, source, tuple(companions), origin)
    cores = getattr(args, "cores", snapshot.requested_processes)
    memory = getattr(args, "maxcore_mb", snapshot.maxcore_mb)
    if cores < snapshot.requested_processes or memory < snapshot.maxcore_mb:
        raise ValueError(f"The native deck requests {snapshot.requested_processes} processes and "
                         f"{snapshot.maxcore_mb} MB per process, exceeding the selected budget.")
    return snapshot, ResourceBudget(cores, 1, cores * memory)


def _structured_input(args):
    from orcaview.cli_project import _job_session, _native_settings
    from orcaview.orca.input import InputCompanionFile, freeze_input

    session = _job_session(args)
    if _native_settings(session, args) is not None:
        raise ValueError("This job contains native-only directives. Run the echoed deck with --native, export it with preview, "
                         "or use --reset-calculation to execute a new structured calculation.")
    spec, charge, multiplicity = configure(session, args)
    session.apply_settings(spec, charge, multiplicity)
    companions = tuple(InputCompanionFile.from_path(role, path.name, path)
                       for role, path in (("external_xyz", args.external_xyz), ("initial_gbw", args.initial_gbw)) if path)
    snapshot = freeze_input(session.document.head, spec, companions=companions)
    return snapshot, ResourceBudget(spec.cores, 1, spec.peak_maxcore_per_process * spec.cores)


def run_attempt(args):
    from orcaview.execution import LocalOrcaRunner
    from orcaview.execution.cli_control import control_attempt

    if args.companion and not args.native:
        raise ValueError("--companion requires --native.")
    if args.native and rdkit_options(args):
        raise ValueError("RDKit import options cannot change a frozen native input.")
    snapshot, budget = _native_input(args) if args.native else _structured_input(args)
    runner = LocalOrcaRunner(args.workdir, budget=budget)
    try:
        started = runner.start(snapshot, args.orca, timeout_seconds=args.timeout)
        with control_attempt(runner.root, started.attempt_id) as cancellation_requested:
            while True:
                try:
                    result = runner.wait(started.attempt_id, timeout=.2)
                    break
                except TimeoutError:
                    if cancellation_requested():
                        runner.cancel(started.attempt_id)
                except KeyboardInterrupt:
                    runner.cancel(started.attempt_id)
                    result = runner.wait(started.attempt_id)
                    break
        report = asdict(result)
        # The full version probe can include the complete ORCA banner. The attempt journal retains it.
        report.pop("version_output")
        print(json.dumps(report, default=str, ensure_ascii=False, indent=2))
        if result.state == "cancelled":
            return 130
        return 0 if result.state == "succeeded" else 1
    finally:
        runner.close()


def show_attempts(args):
    from orcaview.execution.cli_control import attempt_reports
    reports = attempt_reports(args.workdir, args.id or args.cancel, cancel=args.cancel is not None, artifacts=args.artifacts)
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return 0
