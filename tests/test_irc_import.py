"""IRC coordinates stay associated with the matching output step and source."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from orcaview.application.project import load_project, save_project
from orcaview.application.structure_import import OpenedTrajectory, read_structure_file
from orcaview.cli_io import load_session
from orcaview.gui.result_import import read_summary_view


LOG = """CARTESIAN COORDINATES (ANGSTROEM)
---------------------------------
H 0 0 0
H 0 0 1

FINAL SINGLE POINT ENERGY -1.000000000000
Intrinsic Reaction Coordinate Calculation
Nr. of atoms                        .... 2
Direction                           .... Forward and backward
Storing full IRC trajectory in      .... calc_IRC_Full_trj.xyz
Storing forward trajectory in       .... calc_IRC_F_trj.xyz
Storing backward trajectory in      .... calc_IRC_B_trj.xyz
IRC PATH SUMMARY
----------------
Step        E(Eh)      dE(kcal/mol)  max(|G|)   RMS(G)
   1       -1.200000   -125.501891  0.000030  0.000010
   2       -1.000000      0.000000  0.000030  0.000010 <= TS
   3       -1.100000    -62.750947  0.000030  0.000010

****ORCA TERMINATED NORMALLY****
"""


def trajectory(path, frames):
    name = path.stem.removesuffix("_trj")
    text = ""
    for z, energy in frames:
        comment = f"Coordinates from ORCA-job {name}"
        if energy is not None:
            comment += f" E {energy:.12f}"
        text += f"2\n{comment}\nH 0 0 0\nH 0 0 {z}\n"
    path.write_text(text, encoding="utf-8")


class IrcImportTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.log = self.folder / "renamed.log"
        self.log.write_text(LOG, encoding="utf-8")

    def test_named_full_trajectory_and_project_reopen_without_inputs(self):
        file = self.folder / "calc_IRC_Full_trj.xyz"
        trajectory(file, [(2, -1.20000049), (1, -1), (3, -1.10000049)])
        session = load_session(self.log)
        path, = session.log_report.irc_paths
        self.assertEqual([p.coordinate for p in path.points], [-1, 0, 1])
        self.assertEqual([p.atoms[1].z for p in path.points], [2, 1, 3])
        self.assertEqual([p.trajectory_frame for p in path.points], [1, None, 3])
        self.assertEqual(path.points[0].trajectory_source.path_hint, str(file.resolve()))
        self.assertEqual(path.points[1].geometry_line, 1)
        self.assertEqual([p.atoms for p in read_summary_view(self.log, "IRC").report.irc_paths[0].points],
                         [p.atoms for p in path.points])
        target = self.folder / "result.oview.json"
        save_project(session, target)
        self.log.unlink()
        file.unlink()
        self.assertEqual(json.loads(target.read_text())["schema_version"], 17)
        self.assertEqual(load_project(target).log_report, session.log_report)

    def test_rejects_energy_mismatch_and_loads_matching_individual_branch(self):
        full = self.folder / "calc_IRC_Full_trj.xyz"
        trajectory(full, [(2, -1.2), (1, -1), (3, -1.7)])
        forward = self.folder / "calc_IRC_F_trj.xyz"
        trajectory(forward, [(4, -1.1)])
        path, = load_session(self.log).log_report.irc_paths
        self.assertFalse(path.points[0].atoms)
        self.assertEqual(path.points[-1].atoms[1].z, 4)
        self.assertEqual(path.points[-1].trajectory_frame, 1)
        self.assertIsInstance(read_structure_file(forward), OpenedTrajectory)

    def test_legacy_xyz_needs_exact_named_complete_trajectory(self):
        file = self.folder / "calc_IRC_Full_trj.xyz"
        trajectory(file, [(2, None), (1, None), (3, None)])
        path, = load_session(self.log).log_report.irc_paths
        self.assertEqual([p.atoms[1].z for p in path.points], [2, 1, 3])
        trajectory(file, [(2, None), (1, None), (3, None), (4, None)])
        path, = load_session(self.log).log_report.irc_paths
        self.assertEqual([len(p.atoms) for p in path.points], [0, 2, 0])

    def test_colliding_filenames_in_two_jobs_leave_only_log_geometry(self):
        file = self.folder / "calc_IRC_Full_trj.xyz"
        trajectory(file, [(2, -1.2), (1, -1), (3, -1.1)])
        self.log.write_text(f"COMPOUND JOB 1\n{LOG}COMPOUND JOB 2\n{LOG}", encoding="utf-8")
        paths = load_session(self.log).log_report.irc_paths
        self.assertEqual([path.job for path in paths], ["Job 1", "Job 2"])
        self.assertEqual([[len(p.atoms) for p in path.points] for path in paths], [[0, 2, 0], [0, 2, 0]])
