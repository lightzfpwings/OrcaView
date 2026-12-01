"""Exercise NEB band and refined transition-state previews."""

from dataclasses import replace
from importlib.util import find_spec
import os
import unittest

from orcaview.core.models import Atom
from orcaview.core.provenance import ArtifactRef
from orcaview.orca.log_report import parse_log_report
from orcaview.orca.neb import NebPath, NebPoint


def _atoms(z):
    return (Atom("N", 0, 0, z),)


INITIAL = NebPoint(0, -55.45, 0., 80, geometry_line=25, atoms=_atoms(-1))
CI = NebPoint(1, -55.43, 12.55, 81, is_climbing_image=True, geometry_line=40, atoms=_atoms(0))
TS = NebPoint(None, -55.43, 12.55, 82, geometry_line=60, atoms=_atoms(.1))
MISSING = NebPoint(2, -55.45, 0., 83)
FINAL = NebPath("Job 1", (INITIAL, CI, TS, MISSING), complete=True)


@unittest.skipUnless(find_spec("PySide6"), "requires Qt")
class NebDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _dialog(self, paths):
        from orcaview.gui.neb_dialog import NebDialog
        dialog = NebDialog(paths, source_name="job.out")
        self.addCleanup(dialog.close)
        dialog.show()
        self.app.processEvents()
        return dialog

    def test_curve_and_energy_table_open_ci_and_refined_ts_separately(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        dialog = self._dialog((FINAL,))
        self.assertEqual(dialog.table.rowCount(), 4)
        self.assertEqual(dialog.table.item(1, 0).text(), "1 · CI")
        self.assertEqual(dialog.table.item(2, 0).text(), "Refined transition state")
        self.assertEqual(dialog.table.item(2, 3).toolTip(), "job.out")
        first, ci, ts, last = dialog.plot.locations
        self.assertAlmostEqual(last.x() - ci.x(), ci.x() - first.x())
        self.assertAlmostEqual(ts.y(), ci.y())
        self.assertNotEqual(ts.x(), ci.x())

        QTest.mouseDClick(dialog.plot, Qt.MouseButton.LeftButton, pos=ci.toPoint())
        self.assertEqual(dialog.preview.viewport.molecule.atoms, CI.atoms)
        self.assertIn("line 40", dialog.preview.caption.text())
        energy = dialog.table.visualItemRect(dialog.table.item(2, 1)).center()
        QTest.mouseClick(dialog.table.viewport(), Qt.MouseButton.LeftButton, pos=energy)
        QTest.mouseDClick(dialog.table.viewport(), Qt.MouseButton.LeftButton, pos=energy)
        self.assertEqual(dialog.preview.viewport.molecule.atoms, TS.atoms)
        self.assertIn("line 60", dialog.preview.caption.text())

        dialog.units.setCurrentIndex(1)
        self.app.processEvents()
        self.assertFalse(dialog.plot.relative)
        QTest.mouseDClick(dialog.plot, Qt.MouseButton.LeftButton, pos=dialog.plot.locations[3].toPoint())
        self.assertIsNone(dialog.preview.viewport.molecule)
        self.assertIn("No usable coordinates", dialog.preview.caption.text())

    def test_final_summary_is_selected_and_switching_iteration_clears_preview(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        log = ArtifactRef.from_bytes(b"neb log", "orca-neb-log", r"C:\archive\job.NEB.log")
        xyz = ArtifactRef.from_bytes(b"coordinates", "orca-neb-trajectory", r"C:\archive\job_MEP_ALL_trj.xyz")
        frame = replace(CI, geometry_line=None, trajectory_source=xyz, trajectory_frame=12)
        iteration = replace(FINAL, points=(INITIAL, frame, MISSING), iteration=4, iteration_source=log)
        dialog = self._dialog((FINAL, iteration))
        self.assertEqual(dialog.path_choice.currentIndex(), 0)
        self.assertIn("NEB iteration 4", dialog.path_choice.itemText(1))
        QTest.mouseDClick(dialog.plot, Qt.MouseButton.LeftButton, pos=dialog.plot.locations[2].toPoint())
        self.assertEqual(dialog.preview.viewport.molecule.atoms, TS.atoms)
        dialog.path_choice.setCurrentIndex(1)
        self.app.processEvents()
        self.assertEqual(dialog.table.rowCount(), 3)
        self.assertEqual(dialog.table.item(1, 3).toolTip(), "job.NEB.log")
        self.assertIsNone(dialog.preview.viewport.molecule)
        QTest.mouseDClick(dialog.plot, Qt.MouseButton.LeftButton, pos=dialog.plot.locations[1].toPoint())
        self.assertEqual(dialog.preview.viewport.molecule.atoms, CI.atoms)
        self.assertIn("job_MEP_ALL_trj.xyz, frame 12", dialog.preview.caption.text())

    def test_result_button_and_dialog_follow_the_active_log(self):
        from orcaview.gui.foundation_panel import FoundationPanel
        panel = FoundationPanel()
        self.addCleanup(panel.close)
        panel.show()
        text = "****ORCA TERMINATED NORMALLY****\n"
        source = ArtifactRef.from_bytes(text.encode(), "orca-out", "job.out")
        empty = parse_log_report(text, source)
        panel.set_log_report(empty, standalone=True)
        self.assertTrue(panel.neb_button.isHidden())

        panel.set_log_report(replace(empty, neb_paths=(FINAL,)), standalone=True)
        self.assertTrue(panel.neb_button.isVisible())
        self.assertTrue(panel.irc_button.isHidden())
        panel.neb_button.click()
        self.app.processEvents()
        self.assertTrue(panel._neb_dialog.isVisible())
        self.assertEqual(panel._neb_dialog.plot.points, FINAL.points)

        panel.set_log_report(empty, standalone=True)
        self.assertTrue(panel.neb_button.isHidden())
        self.assertIsNone(panel._neb_dialog)
