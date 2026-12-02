"""Bind ORCA optimization energies to sibling XYZ frames without shifting their cycles."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from orcaview.application.project import load_project, save_project
from orcaview.cli_io import load_session
from orcaview.core.provenance import ArtifactRef
from orcaview.orca.log_report import parse_log_report
from orcaview.orca.optimization_trajectories import attach_optimization_trajectories
from orcaview.results.optimization import optimization_runs


_LOG = """====================
INPUT FILE
====================
NAME = original.inp
| 1> ! HF STO-3G OptTS
| 2> %base "calculation 1"
====================
GEOMETRY OPTIMIZATION CYCLE 1
FINAL SINGLE POINT ENERGY -74.100000000001
GEOMETRY OPTIMIZATION CYCLE 2
CARTESIAN COORDINATES (ANGSTROEM)
------------------------------
H 0 0 0
H 0 0 2

FINAL SINGLE POINT ENERGY -74.200000000002
*** FINAL ENERGY EVALUATION AT THE STATIONARY POINT ***
FINAL SINGLE POINT ENERGY -74.300000000003
****ORCA TERMINATED NORMALLY****
"""


def _xyz(name, frames):
    text = []
    for z, energy in frames:
        label = f"Coordinates from ORCA-job {name}"
        if energy is not None:
            label += f" E {energy}"
        text.extend(("2", label, "H 0 0 0", f"H 0 0 {z}"))
    return "\n".join(text) + "\n"


class OptimizationTrajectoryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.log = Path(directory.name, "renamed.out")
        self.path = self.log.with_name("calculation 1_trj.xyz")
        self.valid = [(1, "-74.100000000001"), (2, "-74.200000000002"), (3, "-74.300000000003")]

    def _frames(self, coordinates, text=_LOG):
        self.path.write_text(_xyz("calculation 1", coordinates), encoding="utf-8")
        lines = text.splitlines()
        original = parse_log_report(lines, ArtifactRef.from_bytes(text.encode(), "orca-out"))
        return original, attach_optimization_trajectories(self.log, lines, original)

    def test_renamed_output_and_explicit_base_keep_source_and_original_logged_atoms(self):
        original, frames = self._frames(self.valid)
        run, = optimization_runs(original)
        self.assertEqual([point.step for point in run.points], [1, 2, None])
        self.assertEqual([frame.energy_line for frame in frames], [point.line for point in run.points])
        self.assertEqual([frame.trajectory_frame for frame in frames], [1, None, 3])
        self.assertEqual([frame.atoms[1].z for frame in frames], [1, 2, 3])
        self.assertIs(frames[1], original.optimization_frames[0])
        self.assertEqual(frames[0].trajectory_source.path_hint, str(self.path))
        self.assertEqual(frames[0].trajectory_source, frames[-1].trajectory_source)

    def test_mismatched_energy_or_logged_coordinate_does_not_attach(self):
        for frames in ((self.valid[1], self.valid[0], self.valid[2]),
                       (self.valid[0], (2.1, self.valid[1][1]), self.valid[2])):
            original, resolved = self._frames(frames)
            self.assertEqual(resolved, original.optimization_frames)

    def test_legacy_frames_require_logged_geometry_and_complete_cycle_sequence(self):
        legacy = [(z, None) for z, _ in self.valid]
        _, resolved = self._frames(legacy)
        self.assertEqual([frame.atoms[1].z for frame in resolved], [1, 2, 3])
        partial = _LOG.partition("*** FINAL ENERGY EVALUATION")[0]
        original, resolved = self._frames(legacy, partial)
        self.assertEqual(resolved, original.optimization_frames)
        _, resolved = self._frames(self.valid, partial)
        self.assertEqual([frame.atoms[1].z for frame in resolved], [1, 2])

    def test_project_keeps_xyz_coordinates_when_original_files_are_missing(self):
        log = _LOG.replace("GEOMETRY OPTIMIZATION CYCLE 1", "Total Charge Charge ... 0\n"
                           "Multiplicity Mult ... 1\nGEOMETRY OPTIMIZATION CYCLE 1")
        log = log.replace("****ORCA TERMINATED NORMALLY****", "SCF HESSIAN\nFINAL SINGLE POINT ENERGY -80\n"
                          "****ORCA TERMINATED NORMALLY****")
        self.log.write_text(log, encoding="utf-8")
        self.path.write_text(_xyz("calculation 1", self.valid), encoding="utf-8")
        session = load_session(self.log)
        project = self.log.with_suffix(".oview.json")
        save_project(session, project)
        self.log.unlink()
        self.path.unlink()
        self.assertEqual(json.loads(project.read_text())["schema_version"], 18)
        restored = load_project(project)
        self.assertEqual(restored.log_report.optimization_frames, session.log_report.optimization_frames)
        self.assertEqual(restored.molecule.atoms[1].z, 3)
        energy, = restored.document.records()[1]
        self.assertEqual(energy.values, (-74.300000000003,))
        frame = restored.document.resolve(energy.geometry)
        self.assertEqual(frame.molecule, restored.molecule)
        self.assertEqual(dict(frame.provenance.parameters)["trajectory_frame"], "3")
        self.assertEqual(frame.provenance.parents[1].path_hint, str(self.path.resolve()))
