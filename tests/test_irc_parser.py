"""Regression coverage for ORCA IRC step ordering and source attribution."""

import unittest

from orcaview.core.models import Atom
from orcaview.core.provenance import ArtifactRef
from orcaview.orca.irc import IrcPoint, parse_irc_paths


# Table layout and neighboring lines follow an actual ORCA 6.1.1 bidirectional run.
# Equal backward and forward energies ensure the TS and branches are bound by step.
IRC_LOG = """CARTESIAN COORDINATES (ANGSTROEM)
---------------------------------
H 0.000000 0.000000 0.000000
H 0.800000 0.000000 0.000000

FINAL SINGLE POINT ENERGY -55.437665300941

Intrinsic Reaction Coordinate Calculation
Nr. of atoms                        .... 2
Direction                           .... Forward and backward
Storing full IRC trajectory in      .... example with space_IRC_Full_trj.xyz
Storing forward trajectory in       .... example with space_IRC_F_trj.xyz
Storing backward trajectory in      .... ../example_IRC_B_trj.xyz

*                         FORWARD IRC                      *
Iteration    E(Eh)      dE(kcal/mol)  max(|G|)   RMS(G)
Convergence thresholds                0.002000  0.000500
    0       -55.439565   -1.192323    0.018897  0.006655

*                         BACKWARD IRC                     *
Iteration    E(Eh)      dE(kcal/mol)  max(|G|)   RMS(G)
Convergence thresholds                0.002000  0.000500
    0       -55.439565   -1.192323    0.018897  0.006655

IRC PATH SUMMARY
---------------------------------------------------------------
All gradients are in Eh/Bohr.

Step        E(Eh)      dE(kcal/mol)  max(|G|)   RMS(G)
   1       -55.439565   -1.192323    0.018897  0.006655
   2       -55.437665    0.000000    0.000025  0.000010 <= TS
   3       -55.439565   -1.192323    0.018897  0.006655

SUGGESTED CITATIONS FOR THIS RUN
"""


class IrcParserTests(unittest.TestCase):
    def test_signed_summary_steps_and_only_proven_origin_geometry(self):
        path, = parse_irc_paths(IRC_LOG, 100, "Job 2")
        backward, ts, forward = path.points
        self.assertEqual(path.job, "Job 2")
        self.assertTrue(path.complete)
        self.assertEqual(path.trajectory_names,
                         ("example with space_IRC_Full_trj.xyz", "example with space_IRC_F_trj.xyz"))
        self.assertEqual([point.coordinate for point in path.points], [-1, 0, 1])
        self.assertEqual([point.energy for point in path.points], [-55.439565, -55.437665, -55.439565])
        self.assertTrue(ts.is_transition_state)
        self.assertEqual(ts.geometry_line, 101)
        self.assertEqual(ts.atoms, (Atom("H", 0, 0, 0), Atom("H", .8, 0, 0)))
        self.assertEqual((backward.atoms, forward.atoms), ((), ()))
        source_lines = IRC_LOG.splitlines()
        self.assertTrue(source_lines[ts.line - 101].rstrip().endswith("<= TS"))
        self.assertEqual(forward.line - backward.line, 2)

    def test_single_direction_summary_with_ts_first_and_downhill_without_ts(self):
        headings, _ = IRC_LOG.split("Direction                           .... Forward and backward")
        for direction, steps, flags in [
            ("Forward-only", [0, 1], [True, False]),
            ("Backward-only", [-1, 0], [False, True]),
            ("Downhill", [0, 1], [False, False]),
        ]:
            with self.subTest(direction=direction):
                marker = " <= TS" if direction != "Downhill" else ""
                log = headings + f"""Direction .... {direction}
IRC PATH SUMMARY
Step E(Eh) dE(kcal/mol) max(|G|) RMS(G) B(0,1)
1 -55.437665 0.000000 0.000025 0.000010 0.800000{marker}
2 -55.439565 -1.192323 0.018897 0.006655 0.850000

ORCA TERMINATED NORMALLY
"""
                path, = parse_irc_paths(log)
                self.assertTrue(path.complete)
                self.assertEqual([point.coordinate for point in path.points], steps)
                self.assertEqual([point.is_transition_state for point in path.points], flags)
                self.assertEqual(len(next(point for point in path.points if point.coordinate == 0).atoms), 2)

    def test_truncated_summary_recovers_printed_iteration_rows(self):
        partial = IRC_LOG.split("   3       -55.439565")[0].rstrip()
        path, = parse_irc_paths(partial)
        self.assertFalse(path.complete)
        self.assertEqual([point.coordinate for point in path.points], [-1, 0, 1])
        self.assertLess(path.points[-1].line, path.points[0].line)  # Forward iteration before backward summary.
        only_iterations, = parse_irc_paths(IRC_LOG.split("IRC PATH SUMMARY")[0])
        self.assertFalse(only_iterations.complete)
        self.assertEqual(only_iterations.points[1].energy, -55.437665300941)
        self.assertEqual(only_iterations.points[1].line, 6)

    def test_unverified_geometry_and_other_calculations_do_not_bind(self):
        for log in (
            IRC_LOG.replace("FINAL SINGLE POINT ENERGY -55.437665300941", "FINAL SINGLE POINT ENERGY -56.0"),
            IRC_LOG.replace("Nr. of atoms                        .... 2", "Nr. of atoms .... 3"),
            IRC_LOG.replace("H 0.800000 0.000000 0.000000", "H 0.800000 0.000000 INVALID"),
        ):
            with self.subTest(log=log):
                path, = parse_irc_paths(log)
                self.assertTrue(path.complete)
                self.assertTrue(all(not point.atoms and point.geometry_line is None for point in path.points))
        self.assertEqual(parse_irc_paths("| 4> IRC PATH SUMMARY\nStep E(Eh) dE(kcal/mol) max(|G|) RMS(G)\n1 1 1 1 1"), ())
        self.assertEqual(parse_irc_paths("IRC PATH SUMMARY\nStep E(Eh) dE(kcal/mol) max(|G|) RMS(G)\n1 1e999 0 0 0"), ())

    def test_point_geometry_requires_a_single_source_and_positive_frame(self):
        source = ArtifactRef.from_bytes(b"xyz", "orca-irc-trajectory")
        atoms = (Atom("H", 0, 0, 0),)
        point = IrcPoint(1.0, -1.0, 20, atoms=atoms, trajectory_source=source, trajectory_frame=1)
        self.assertEqual(point.trajectory_source.sha256, source.sha256)
        for geometry_line, trajectory_frame in ((None, None), (None, 0), (3, 1)):
            with self.subTest(geometry_line=geometry_line, trajectory_frame=trajectory_frame):
                with self.assertRaises(ValueError):
                    IrcPoint(1.0, -1.0, 20, geometry_line, atoms,
                             trajectory_source=source, trajectory_frame=trajectory_frame)


if __name__ == "__main__":
    unittest.main()
