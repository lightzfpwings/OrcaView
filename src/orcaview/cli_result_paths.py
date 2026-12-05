"""Result frame, reaction path and compound-job selections for noninteractive use."""

from dataclasses import asdict, replace
import re

from orcaview.application.result_frames import result_frames
from orcaview.application.structure_import import OpenedTrajectory


def job_label(text):
    first = text.split(" · ", 1)[0]
    return first if re.fullmatch(r"Job \d+", first) else ""


def report_jobs(report):
    if not report:
        return []
    labels = {s.job for s in report.input_settings}
    labels.update(job_label(p.context) for p in report.properties)
    labels.update(job_label(t.title) for t in (*report.spectra, *report.normal_modes))
    labels.update(p.job for p in (*report.irc_paths, *report.neb_paths))
    numbered = sorted((label for label in labels if re.fullmatch(r"Job \d+", label)),
                      key=lambda label: int(label.split()[-1]))
    other = sorted(labels.difference(numbered, {""}))
    return numbered + other or [""]


def scope_report(report, selector):
    from orcaview.cli_io import choose_log_job

    job = choose_log_job(report_jobs(report), selector, lambda label: label)
    if not job:
        return report
    props = tuple(p for p in report.properties if job_label(p.context) == job)
    lines = {p.line for p in props}
    return replace(report, properties=props,
                   spectra=tuple(t for t in report.spectra if job_label(t.title) == job),
                   normal_modes=tuple(g for g in report.normal_modes if job_label(g.title) == job),
                   optimization_frames=tuple(f for f in report.optimization_frames if f.energy_line in lines),
                   optimization_criteria=tuple(c for c in report.optimization_criteria if c.energy_line in lines),
                   irc_paths=tuple(p for p in report.irc_paths if p.job == job),
                   neb_paths=tuple(p for p in report.neb_paths if p.job == job),
                   input_settings=tuple(s for s in report.input_settings if s.job == job))


def frames_inventory(session, report, job=None):
    if isinstance(session, OpenedTrajectory):
        return [dict(number=n, kind="xyz", atoms=len(f.record.molecule.atoms), comment=f.comment,
                     source_unit=f.record.source_unit) for n, f in enumerate(session.frames, 1)]
    return [dict(number=n, kind=f.kind, run=f.run, step=f.step, job=f.job, energy_Eh=f.energy,
                 energy_line=f.line, atoms=len(f.frame.atoms), geometry_line=f.frame.geometry_line,
                 trajectory_frame=f.frame.trajectory_frame,
                 trajectory_file=f.frame.trajectory_source.path_hint if f.frame.trajectory_source else None)
            for n, f in enumerate(result_frames(report), 1) if job is None or f.job == job]


def frame_output(session, number, job=None):
    if isinstance(session, OpenedTrajectory):
        if not 1 <= number <= len(session.frames):
            raise ValueError(f"XYZ frame must be between 1 and {len(session.frames)}.")
        frame = session.frames[number - 1]
        return frame.record.molecule, {"number": number, "comment": frame.comment, "source": asdict(session.source)}
    from orcaview.cli_io import session_from_result_frame

    snapshot = session_from_result_frame(session, number).document.head
    selected_job = dict(snapshot.provenance.parameters).get("job", "")
    if job is not None and job != selected_job:
        raise ValueError("The selected frame belongs to a different log job.")
    return snapshot.molecule, {"number": number, "job": selected_job, "provenance": asdict(snapshot.provenance)}


def paths_output(report, kind):
    paths = getattr(report, kind + "_paths", ()) if report else ()
    if not paths:
        raise ValueError(f"No {kind.upper()} paths were found.")
    rows = []
    for n, path in enumerate(paths, 1):
        for point in path.points:
            row = dict(path=n, job=path.job, complete=path.complete, energy_Eh=point.energy,
                       energy_line=point.line, atoms=len(point.atoms), geometry_line=point.geometry_line,
                       trajectory_frame=point.trajectory_frame)
            if kind == "irc":
                row.update(step=int(point.coordinate), transition_state=point.is_transition_state)
            else:
                row.update(kind=path.kind, iteration=path.iteration, image=point.image,
                           climbing=point.is_climbing_image, relative_energy_kcal_mol=point.relative_energy)
            rows.append(row)
    return {"source": asdict(report.source), "energy_unit": "Eh", "paths": [asdict(path) for path in paths]}, rows


def dict_table(rows):
    columns = tuple(rows[0]) if rows else ()
    return columns, (tuple(row.get(key) for key in columns) for row in rows)


def atoms_table(molecule):
    return ("atom", "element", "x (angstrom)", "y (angstrom)", "z (angstrom)"), (
        (i, atom.element, atom.x, atom.y, atom.z) for i, atom in enumerate(molecule.atoms, 1))
