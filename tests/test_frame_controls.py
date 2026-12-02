"""Promote only the current preview with its matching coordinate source."""

from importlib.util import find_spec
import os
from pathlib import Path
import unittest

from orcaview.core.models import Atom
from orcaview.core.provenance import ArtifactRef
from orcaview.io.babel_structure import read_xyz_frames
from orcaview.orca.irc import IrcPath, IrcPoint
from orcaview.orca.neb import NebPath, NebPoint


@unittest.skipUnless(find_spec("PySide6"), "requires Qt")
class FrameControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_xyz_action_passes_the_current_frame_and_keeps_the_viewer_open(self):
        from PySide6.QtWidgets import QPushButton
        from orcaview.gui.trajectory_dialog import TrajectoryDialog
        data = b"1\na\nH 0 0 0\n1\nb\nH 0 0 2\n"
        path = Path("trajectory.xyz").absolute()
        source = ArtifactRef.from_bytes(data, "xyz-trajectory", str(path))
        frames = read_xyz_frames(data, path.stem)
        dialog = TrajectoryDialog(path, frames, source=source)
        self.addCleanup(dialog.close)
        dialog.show()
        requests = []
        dialog.frame_requested.connect(requests.append)
        dialog.preview.findChild(QPushButton, "viewAlongX").click()
        dialog.frame_number.setValue(2)
        self.assertEqual(dialog.preview.viewport.camera_transform(1, 0, 0), (0, 0, 1))
        dialog.preview.use_frame_button.click()
        selection, = requests
        self.assertEqual(selection.record, frames[1].record)
        self.assertEqual(selection.provenance.parents, (source,))
        self.assertEqual(dict(selection.provenance.parameters)["trajectory_frame"], "2")
        self.assertTrue(dialog.isVisible())

    def test_selecting_a_different_result_disables_the_previous_preview_action(self):
        from orcaview.gui.irc_dialog import IrcDialog
        source = ArtifactRef.from_bytes(b"output", "orca-out", "calc.out")
        atoms = (Atom("H", 0, 0, 1),)
        path = IrcPath("Job 2", (IrcPoint(-1, -1.1, 42, geometry_line=20, atoms=atoms),
                                 IrcPoint(0, -1.0, 46)))
        dialog = IrcDialog((path,), source=source)
        self.addCleanup(dialog.close)
        requests = []
        dialog.preview.frame_requested.connect(requests.append)
        dialog._show_frame(0)
        self.assertTrue(dialog.preview.use_frame_button.isEnabled())
        dialog.table.selectRow(1)
        self.assertFalse(dialog.preview.use_frame_button.isEnabled())
        dialog.preview.use_frame_button.click()
        self.assertFalse(requests)
        dialog._show_frame(1)
        self.assertFalse(dialog.preview.use_frame_button.isEnabled())
        dialog._show_frame(0)
        dialog.preview.use_frame_button.click()
        selection, = requests
        self.assertEqual(selection.record.molecule.atoms, atoms)
        self.assertEqual(selection.job, "Job 2")
        self.assertEqual(dict(selection.provenance.parameters),
                         {"geometry_line": "20", "energy_line": "42", "job": "Job 2"})

    def test_neb_previews_separate_trajectory_and_energy_log_provenance(self):
        from orcaview.gui.neb_dialog import NebDialog
        source = ArtifactRef.from_bytes(b"output", "orca-out", "calc.out")
        log = ArtifactRef.from_bytes(b"energy", "orca-neb-log", "calc.NEB.log")
        xyz = ArtifactRef.from_bytes(b"coordinates", "orca-neb-trajectory", "calc_MEP_ALL_trj.xyz")
        atoms = (Atom("H", 0, 0, 1),)
        point = NebPoint(0, -1.1, 0.0, 42, atoms=atoms, trajectory_source=xyz, trajectory_frame=3)
        path = NebPath("Job 1", (point,), iteration=2, iteration_source=log)
        dialog = NebDialog((path,), source=source)
        self.addCleanup(dialog.close)
        requests = []
        dialog.preview.frame_requested.connect(requests.append)
        dialog._show_frame(0)
        dialog.preview.use_frame_button.click()
        selection, = requests
        self.assertEqual(selection.provenance.parents, (xyz, log, source))
        self.assertEqual(dict(selection.provenance.parameters)["trajectory_frame"], "3")

    def test_optimization_passes_the_requested_cycle_geometry(self):
        from orcaview.gui.optimization_curve import OptimizationCurveDialog
        from orcaview.orca.log_properties import OptimizationFrame
        from orcaview.results.optimization import OptimizationPoint, OptimizationRun
        source = ArtifactRef.from_bytes(b"optimization", "orca-out", "opt.log")
        run = OptimizationRun("", (OptimizationPoint(1, -1.0, 20, False),
                                    OptimizationPoint(None, -1.1, 41, False)))
        frames = (OptimizationFrame(20, 10, (Atom("H", 0, 0, 1),)),
                  OptimizationFrame(41, 28, (Atom("H", 0, 0, 2),)))
        dialog = OptimizationCurveDialog((run,), source=source, frames=frames)
        self.addCleanup(dialog.close)
        requests = []
        dialog.preview.frame_requested.connect(requests.append)
        dialog._show_frame(0)
        dialog.preview.use_frame_button.click()
        selection, = requests
        self.assertEqual(selection.record.molecule.atoms, frames[0].atoms)
        self.assertEqual(dict(selection.provenance.parameters), {"geometry_line": "10", "energy_line": "20"})
