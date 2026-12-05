"""Coordinate-bearing points of ORCA result curves, with their source and calculation."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace

from orcaview.core.models import CalculationSpec, Molecule
from orcaview.core.provenance import ArtifactRef, Provenance
from orcaview.io.structure_record import StructureRecord
from orcaview.orca.irc import IrcPoint
from orcaview.orca.neb import NebPoint
from orcaview.orca.log_properties import OptimizationFrame
from orcaview.results.optimization import optimization_runs


@dataclass(frozen=True)
class FrameSelection:
    record: StructureRecord
    provenance: Provenance
    job: str = ""


def frame_task_parameters(selection, *, current=None, calculation=None, settings=None):
    """Resolve a continuation frame's electronic state and method for both front ends."""
    molecule = selection.record.molecule
    source = None
    if current is not None and Counter(a.element for a in current.atoms) == Counter(a.element for a in molecule.atoms):
        source = current
    elif settings is not None and settings.charge is not None and settings.multiplicity is not None:
        source = settings
    if source is not None:
        molecule = replace(molecule, charge=source.charge, multiplicity=source.multiplicity)
    try:
        molecule.validate()
    except ValueError:
        if source is not None:
            raise
        neutral = replace(molecule, charge=0)
        molecule = replace(neutral, multiplicity=1 + neutral.electron_count % 2)
        molecule.validate()
    spec = calculation or (settings.calculation if settings is not None else None) or CalculationSpec()
    return molecule, spec


def result_frame_selection(molecule, frame, report_source, energy_line, job, *, energy_source=None):
    """Retain the exact coordinate source and the associated energy observation."""
    coordinate_source = frame.trajectory_source or report_source
    if coordinate_source is None:
        return None
    energy_source = energy_source or report_source
    parents = tuple(dict.fromkeys(source for source in (coordinate_source, energy_source, report_source)
                                  if source is not None))
    location = (("geometry_line", str(frame.geometry_line)) if frame.geometry_line is not None
                else ("trajectory_frame", str(frame.trajectory_frame)))
    parameters = [location, ("energy_line", str(energy_line))]
    if job:
        parameters.append(("job", job))
    origin = Provenance("trajectory-frame", parents=parents, parameters=tuple(parameters))
    return FrameSelection(StructureRecord(molecule), origin, job)


@dataclass(frozen=True)
class ReportFrame:
    kind: str
    run: int
    step: int | str
    job: str
    energy: float
    line: int
    frame: OptimizationFrame | IrcPoint | NebPoint
    energy_source: ArtifactRef

    def selection(self, report):
        molecule = Molecule(f"{self.kind} {self.step}", self.frame.atoms)
        return result_frame_selection(molecule, self.frame, report.source, self.line, self.job,
                                      energy_source=self.energy_source)


def result_frames(report):
    if report is None:
        return
    optimized = {frame.energy_line: frame for frame in report.optimization_frames}
    for n, run in enumerate(optimization_runs(report), 1):
        for point in run.points:
            frame = optimized.get(point.line)
            if frame is not None:
                step = "final" if point.step is None else point.step
                yield ReportFrame("optimization", n, step, run.job, point.energy, point.line, frame, report.source)
    for n, path in enumerate(report.irc_paths, 1):
        for point in path.points:
            if point.atoms:
                yield ReportFrame("irc", n, int(point.coordinate), path.job, point.energy, point.line, point, report.source)
    for n, path in enumerate(report.neb_paths, 1):
        source = path.iteration_source or report.source
        for point in path.points:
            if point.atoms:
                step = "refined-ts" if point.image is None else point.image
                yield ReportFrame("neb", n, step, path.job, point.energy, point.line, point, source)


def select_result_frame(report, number):
    for i, frame in enumerate(result_frames(report), 1):
        if i == number:
            return frame.selection(report)
    raise ValueError(f"Unknown result frame {number}. Use results --frames to list coordinate-bearing points.")
