"""Exercise IRC curve navigation without changing the currently viewed result."""

from dataclasses import replace
from importlib.util import find_spec
import os
import unittest

from orcaview.core.models import Atom
from orcaview.core.provenance import ArtifactRef
from orcaview.orca.irc import IrcPath, IrcPoint
from orcaview.orca.log_report import parse_log_report


BACKWARD = IrcPoint(-2, -20.3, 80, 40, (Atom("H", 0, 0, -2),))
TS = IrcPoint(0, -20.0, 82, 20, (Atom("H", 0, 0, 0),), is_transition_state=True)
FORWARD = IrcPoint(1, -20.2, 83, 62, (Atom("H", 0, 0, 1),))
MISSING = IrcPoint(3, -20.4, 85, None, ())
PATH = IrcPath("Job 1", (BACKWARD, TS, FORWARD, MISSING))


@unittest.skipUnless(find_spec("PySide6"), "requires Qt")
class IrcDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _dialog(self, paths):
        from orcaview.gui.irc_dialog import IrcDialog
        dialog = IrcDialog(paths)
        self.addCleanup(dialog.close)
        dialog.show()
        self.app.processEvents()
        return dialog

    def test_step_ticks_are_integers_and_include_the_origin(self):
        from orcaview.gui.irc_dialog import _step_ticks
        self.assertEqual(list(_step_ticks(-6, 9, 6)), [-6, -3, 0, 3, 6, 9])
        self.assertEqual(list(_step_ticks(0, 1, 6)), [0, 1])
        self.assertEqual(list(_step_ticks(0, 0, 6)), [0])

    def test_positions_follow_signed_step_and_both_activation_routes_open_the_exact_frame(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        dialog = self._dialog((PATH,))
        self.assertEqual(dialog.table.rowCount(), 4)
        self.assertEqual([dialog.table.item(i, 0).text() for i in range(4)], ["-2", "0", "+1", "+3"])
        self.assertEqual([dialog.table.item(i, 1).text() for i in range(4)],
                         ["Backward IRC", "Transition state (TS)", "Forward IRC", "Forward IRC"])
        backward, zero, forward, last = dialog.plot.locations
        self.assertAlmostEqual(zero.x() - backward.x(), 2 * (forward.x() - zero.x()))
        self.assertAlmostEqual(last.x() - forward.x(), zero.x() - backward.x())
        self.assertLess(zero.y(), backward.y())
        self.assertLess(zero.y(), forward.y())

        QTest.mouseClick(dialog.plot, Qt.MouseButton.LeftButton, pos=backward.toPoint())
        self.assertEqual(dialog.table.currentRow(), 0)
        self.assertIsNone(dialog.preview.viewport.molecule)
        QTest.mouseDClick(dialog.plot, Qt.MouseButton.LeftButton, pos=backward.toPoint())
        self.assertEqual(dialog.preview.viewport.molecule.atoms, BACKWARD.atoms)

        position = dialog.table.visualItemRect(dialog.table.item(2, 2)).center()
        QTest.mouseClick(dialog.table.viewport(), Qt.MouseButton.LeftButton, pos=position)
        QTest.mouseDClick(dialog.table.viewport(), Qt.MouseButton.LeftButton, pos=position)
        self.assertEqual(dialog.preview.viewport.molecule.atoms, FORWARD.atoms)
        self.assertIn("line 62", dialog.preview.caption.text())

        QTest.mouseDClick(dialog.plot, Qt.MouseButton.LeftButton, pos=last.toPoint())
        self.assertEqual(dialog.table.currentRow(), 3)
        self.assertIsNone(dialog.preview.viewport.molecule)
        self.assertFalse(dialog.preview.reset.isEnabled())
        self.assertIn("No usable coordinates", dialog.preview.caption.text())

    def test_job_change_clears_preview_and_downhill_zero_is_not_a_ts(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        start = replace(TS, line=102, geometry_line=90, is_transition_state=False)
        source = ArtifactRef.from_bytes(b"trajectory", "orca-irc-trajectory", "/tmp/example_IRC_D_trj.xyz")
        downhill_frame = replace(FORWARD, line=103, geometry_line=None, trajectory_source=source, trajectory_frame=2)
        downhill = IrcPath("Job 2", (start, downhill_frame))
        dialog = self._dialog((PATH, downhill))
        self.assertIn("Job 2", dialog.path_choice.itemText(1))
        QTest.mouseDClick(dialog.plot, Qt.MouseButton.LeftButton, pos=dialog.plot.locations[1].toPoint())
        self.assertEqual(dialog.preview.viewport.molecule.atoms, TS.atoms)
        dialog.path_choice.setCurrentIndex(1)
        self.app.processEvents()
        self.assertEqual(dialog.table.rowCount(), 2)
        self.assertEqual(dialog.table.item(0, 1).text(), "IRC start")
        self.assertEqual(dialog.table.item(1, 1).text(), "Downhill IRC")
        self.assertIsNone(dialog.preview.viewport.molecule)
        QTest.mouseDClick(dialog.plot, Qt.MouseButton.LeftButton, pos=dialog.plot.locations[1].toPoint())
        self.assertEqual(dialog.preview.viewport.molecule.atoms, FORWARD.atoms)
        self.assertIn("example_IRC_D_trj.xyz, frame 2", dialog.preview.caption.text())

    def test_result_button_uses_standalone_report_and_closes_when_report_changes(self):
        from orcaview.gui.foundation_panel import FoundationPanel
        panel = FoundationPanel()
        self.addCleanup(panel.close)
        panel.show()
        text = "****ORCA TERMINATED NORMALLY****\n"
        source = ArtifactRef.from_bytes(text.encode(), "orca-out", "irc.log")
        empty = parse_log_report(text, source)
        panel.set_log_report(empty, standalone=True)
        self.assertTrue(panel.showing_independent_log)
        self.assertTrue(panel.irc_button.isHidden())

        panel.set_log_report(replace(empty, irc_paths=(PATH,)), standalone=True)
        self.assertTrue(panel.irc_button.isVisible())
        self.assertTrue(panel.curve_button.isHidden())
        panel.irc_button.click()
        self.app.processEvents()
        self.assertTrue(panel._irc_dialog.isVisible())
        self.assertEqual(panel._irc_dialog.plot.points, PATH.points)

        panel.set_log_report(empty, standalone=True)
        self.assertTrue(panel.irc_button.isHidden())
        self.assertIsNone(panel._irc_dialog)
