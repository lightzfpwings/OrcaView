"""Read scientific results and export spectra without an interactive desktop."""

import csv
from dataclasses import asdict
from io import StringIO
import json
from pathlib import Path

from orcaview.gui.result_display import log_property_series, source_label
from orcaview.results.optimization import optimization_runs


def register(sub):
    results = sub.add_parser("results", help="Inspect result history, geometry, datasets and source evidence")
    results.add_argument("input", type=Path, help="OrcaView project, ORCA log or structure")
    select = results.add_mutually_exclusive_group()
    select.add_argument("--geometry", metavar="SELECTOR", help="Geometry number, snapshot ID or frame ID")
    select.add_argument("--dataset", metavar="SELECTOR", help="Dataset number, ID or unique kind")
    select.add_argument("--properties", action="store_true", help="All printed calculation properties")
    select.add_argument("--property", metavar="SERIES", help="Property series number or unique label")
    select.add_argument("--jobs", action="store_true", help="List printed job labels and available input settings")
    select.add_argument("--frames", action="store_true", help="List coordinate-bearing XYZ, optimization, IRC or NEB frames")
    select.add_argument("--frame", type=int, help="Export a one-based entry from --frames")
    select.add_argument("--irc", action="store_true", help="Export signed IRC steps, energies and available coordinates")
    select.add_argument("--neb", action="store_true", help="Export NEB images, iterations and refined transition states")
    results.add_argument("--log-job", help="Limit reported observations to the printed job number or label")
    select.add_argument("--optimization", action="store_true", help="Printed geometry optimization steps and energies")
    select.add_argument("--normal-modes", action="store_true", help="Vibrational frequencies, reference atoms and displacement vectors")
    select.add_argument("--evidence", action="store_true", help="Recorded sources, paths and checksums")
    select.add_argument("--all", action="store_true", help="Full JSON with all snapshots, datasets and log tables")
    results.add_argument("--format", choices=("json", "csv", "tsv", "xyz"), default="json")
    results.add_argument("-o", "--output", type=Path, help="Write to a file (default: standard output)")
    results.add_argument("--finite", action="store_true", help="Use the finite structure of a periodic input")
    results.set_defaults(handler=_results)

    from orcaview.cli_curve import register as register_curve
    from orcaview.cli_spectrum import register as register_spectrum
    register_curve(sub)
    register_spectrum(sub)


def _pick(items, selector, keys, name):
    if selector is None:
        if len(items) == 1:
            return items[0]
        raise ValueError(f"Select one of the {len(items)} {name} entries by number.")
    if selector.isascii() and selector.isdecimal():
        position = int(selector)
        if 1 <= position <= len(items):
            return items[position - 1]
    matches = [item for item in items if selector in keys(item)]
    if len(matches) != 1:
        raise ValueError(f"Expected one {name} matching {selector!r}, found {len(matches)}. Use its listed number.")
    return matches[0]


def _delimited(columns, rows, delimiter=","):
    stream = StringIO(newline="")
    writer = csv.writer(stream, delimiter=delimiter)
    writer.writerow(columns)
    writer.writerows(rows)
    return stream.getvalue()


def pick_dataset(datasets, selector, geometry=None):
    # Older projects can retain the native import's missing Mulliken record
    # alongside a measured charge column for the same frame. Both keep their IDs.
    measured = {d.geometry for d in datasets if d.kind == selector and d.values is not None}
    def keys(d):
        if geometry is not None and d.geometry != geometry:
            return ()
        if (d.kind == "mulliken-charge" and d.values is None and d.missing_reason
                and d.provenance.kind == "orca-native-import" and d.geometry in measured):
            return (d.dataset_id,)
        return d.dataset_id, d.kind
    return _pick(datasets, selector, keys, "dataset")


def _json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _spectrum_entries(report):
    return [{"number": index, "kind": table.kind, "title": table.title, "source_line": table.source_line,
             "rows": len(table.rows), "columns": table.columns}
            for index, table in enumerate(report.spectra, 1)] if report else []


def _evidence(report, snapshots, datasets):
    sources = {}
    if report:
        sources[report.source.artifact_id] = report.source
        for frame in report.optimization_frames:
            if frame.trajectory_source:
                sources[frame.trajectory_source.artifact_id] = frame.trajectory_source
        for path in (*report.irc_paths, *report.neb_paths):
            iteration = getattr(path, "iteration_source", None)
            if iteration:
                sources[iteration.artifact_id] = iteration
            for point in path.points:
                if point.trajectory_source:
                    sources[point.trajectory_source.artifact_id] = point.trajectory_source
    for record in (*snapshots, *datasets):
        for source in record.provenance.parents:
            sources[source.artifact_id] = source
    for data in datasets:
        if data.array_ref:
            sources[data.array_ref.artifact_id] = data.array_ref
    return [asdict(source) for source in sources.values()]


def _inventory(snapshots, datasets, report, series):
    return {
        "geometries": [{"number": n, **asdict(s.ref), "atoms": len(s.atom_ids),
                        "geometry_sha256": s.content_hash, "source_type": source_label(s, None)} for n, s in enumerate(snapshots, 1)],
        "datasets": [{"number": n, "id": d.dataset_id, "kind": d.kind, "unit": d.unit, "shape": d.shape,
                      "geometry": asdict(d.geometry), "missing_reason": d.missing_reason}
                     for n, d in enumerate(datasets, 1)],
        "status": report.status if report else None,
        "source": asdict(report.source) if report else None,
        "properties": [{"number": n, **asdict(group[0]), "observations": len(group)}
                       for n, group in enumerate(series, 1)],
        "spectra": _spectrum_entries(report),
        "optimizations": [{"number": n, "job": run.job, "points": len(run.points)}
                          for n, run in enumerate(optimization_runs(report), 1)],
        "irc_paths": [{"number": n, "job": p.job, "points": len(p.points), "complete": p.complete}
                      for n, p in enumerate(report.irc_paths, 1)] if report else [],
        "neb_paths": [{"number": n, "job": p.job, "kind": p.kind, "iteration": p.iteration, "points": len(p.points)}
                      for n, p in enumerate(report.neb_paths, 1)] if report else [],
        "normal_mode_groups": [{"number": n, "title": group.title, "source_line": group.source_line,
                                "modes": len(group.modes), "atoms": len(group.atoms)}
                               for n, group in enumerate(report.normal_modes, 1)] if report else [],
    }


def _atomic_table(snapshot, dataset=None):
    columns = ["atom", "id", "element", "x (angstrom)", "y (angstrom)", "z (angstrom)"]
    values = {}
    if dataset:
        columns.extend([f"value ({dataset.unit})", "value_status"])
        values = dict(zip(dataset.axes[0].ids, dataset.values or [None] * len(dataset.axes[0].ids)))
    rows = []
    for index, (identity, atom) in enumerate(zip(snapshot.atom_ids, snapshot.molecule.atoms), 1):
        row = [index, identity, atom.element, atom.x, atom.y, atom.z]
        if dataset:
            value = values.get(identity)
            if identity not in values:
                status = "off-axis"
            elif dataset.array_ref:
                status = "not loaded"
            else:
                status = "missing" if value is None else "available"
            row.extend([value, status])
        rows.append(row)
    return columns, rows


def _results(args):
    from orcaview.cli_io import check_output, choose_log_job, load_session, write_text
    from orcaview.application.structure_import import OpenedTrajectory
    from orcaview.cli_result_paths import (
        atoms_table, dict_table, frame_output, frames_inventory, paths_output, report_jobs, scope_report,
    )
    from orcaview.io.xyz import write_xyz

    check_output(args.input, args.output)
    session = load_session(args.input, finite=args.finite, allow_trajectory=True)
    trajectory = isinstance(session, OpenedTrajectory)
    snapshots, datasets = ((), ()) if trajectory else session.document.records()
    report = None if trajectory else session.log_report
    whole_report = report
    selected_job = None
    if report and args.output:
        for source in _evidence(report, snapshots, datasets):
            if source["path_hint"] and Path(source["path_hint"]).is_file():
                check_output(source["path_hint"], args.output)
    if args.log_job is not None:
        jobs = report_jobs(report)
        selected_job = choose_log_job(jobs, args.log_job, lambda label: label)
        report = scope_report(report, args.log_job)
        if len(jobs) > 1:
            if args.geometry is not None or args.dataset is not None:
                session = load_session(args.input, finite=args.finite, log_job=selected_job)
                snapshots, datasets = session.document.records()
            else:
                snapshots, datasets = (), ()
    # A standalone log's empty draft is a storage container, not a measured geometry.
    if report and len(snapshots) == 1 and not snapshots[0].atom_ids:
        snapshots = ()
    series = log_property_series(report) if report else ()
    table = None
    molecule = None
    if args.frame is not None or (trajectory and args.geometry is not None):
        try:
            number = args.frame if args.frame is not None else int(args.geometry)
        except ValueError as exc:
            raise ValueError("Select an XYZ frame by its one-based number.") from exc
        molecule, payload = frame_output(session, number, selected_job)
        payload["molecule"] = asdict(molecule)
        table = atoms_table(molecule)
    elif args.frames:
        payload = frames_inventory(session, whole_report, selected_job)
        table = dict_table(payload)
    elif args.jobs:
        payload = []
        for number, label in enumerate(report_jobs(report), 1):
            spec = report.settings_for_job(label)
            payload.append(dict(number=number, job=label, input_line=spec.line if spec else None,
                                charge=spec.charge if spec else None, multiplicity=spec.multiplicity if spec else None,
                                native_input_available=bool(spec)))
        table = dict_table(payload)
    elif args.irc or args.neb:
        payload, rows = paths_output(report, "irc" if args.irc else "neb")
        table = dict_table(rows)
    elif trajectory:
        if args.dataset or args.property or args.properties or args.optimization or args.normal_modes:
            raise ValueError("An XYZ trajectory contains frames. Use --frames or --frame NUMBER.")
        payload = {"source": asdict(session.source), "frames": frames_inventory(session, None)}
        if args.evidence:
            payload = [asdict(session.source)]
            table = dict_table(payload)
        elif args.all:
            payload["geometries"] = [asdict(f.record.molecule) for f in session.frames]
    elif args.geometry is not None:
        snapshot = _pick(snapshots, args.geometry, lambda s: (s.ref.snapshot_id, s.ref.frame_id), "geometry")
        payload = asdict(snapshot)
        molecule = snapshot.molecule
        payload["source_type"] = source_label(snapshot, None)
        table = _atomic_table(snapshot)
    elif args.dataset is not None:
        data = pick_dataset(datasets, args.dataset)
        snapshot = session.document.resolve(data.geometry)
        payload = asdict(data)
        payload["source_type"] = source_label(snapshot, data)
        if len(data.axes) == 1 and data.axes[0].kind == "atom":
            table = _atomic_table(snapshot, data)
        else:
            table = (("flat_index", f"value ({data.unit})"), enumerate(data.values or (), 1))
        if args.format == "json" and len(data.axes) == 1 and data.axes[0].kind == "atom":
            payload["atoms"] = [dict(zip(table[0], row)) for row in table[1]]
    elif args.properties or args.property is not None:
        props = (report.properties if report else ()) if args.properties else _pick(
            series, args.property, lambda group: (group[0].label,), "property series")
        columns = ("group", "label", "context", "value", "unit", "line")
        table = (columns, (tuple(getattr(p, field) for field in columns) for p in props))
        payload = {"source": asdict(report.source) if report else None, "properties": [asdict(p) for p in props]}
    elif args.optimization:
        runs = optimization_runs(report)
        if not runs:
            raise ValueError("This report contains no geometry optimization cycle energies.")
        if args.format == "json":
            payload = {"source": asdict(report.source), "energy_unit": "Eh", "runs": [asdict(run) for run in runs]}
        else:
            columns = ("run", "job", "step", "energy_Eh", "source_line", "scf_warning")
            table = columns, ((n, run.job, "final" if p.step is None else p.step, p.energy, p.line, p.scf_warning)
                              for n, run in enumerate(runs, 1) for p in run.points)
    elif args.normal_modes:
        if not report or not report.normal_modes:
            raise ValueError("No complete normal-mode displacement vectors with matching coordinates were found.")
        if args.format == "json":
            payload = {"source": asdict(report.source), "coordinate_unit": "angstrom", "frequency_unit": "cm-1",
                       "groups": [asdict(group) for group in report.normal_modes]}
        else:
            columns = ("group", "mode", "frequency_cm-1", "atom", "element", "x_angstrom", "y_angstrom", "z_angstrom",
                       "dx", "dy", "dz", "geometry_line", "frequency_line", "vector_line")
            table = columns, ((n, mode.index, mode.frequency, atom_no, atom.element, atom.x, atom.y, atom.z, *vector,
                               group.geometry_line, group.frequency_line, mode.source_line)
                              for n, group in enumerate(report.normal_modes, 1) for mode in group.modes
                              for atom_no, (atom, vector) in enumerate(zip(group.atoms, mode.displacements), 1))
    elif args.evidence:
        payload = _evidence(report, snapshots, datasets)
        columns = ("artifact_id", "format", "path_hint", "sha256")
        table = (columns, (tuple(source[c] for c in columns) for source in payload))
    elif args.all:
        payload = {"geometries": [asdict(s) for s in snapshots], "datasets": [asdict(d) for d in datasets],
                   "log_report": asdict(report) if report else None}
    else:
        payload = _inventory(snapshots, datasets, report, series)

    if args.format == "xyz":
        if molecule is None:
            raise ValueError("Select a geometry or frame for XYZ output.")
        text = write_xyz(molecule)
    elif args.format == "json":
        text = _json(payload)
    elif table is not None:
        text = _delimited(*table, delimiter="," if args.format == "csv" else "\t")
    else:
        raise ValueError("Select a geometry, dataset, property table, optimization, normal modes or source evidence for CSV/TSV output.")
    write_text(args.output, text)
    return 0
