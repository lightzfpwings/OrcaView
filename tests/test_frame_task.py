"""The frame action creates an independent input with the selected settings and coordinates."""

from dataclasses import replace
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from orcaview.cli_io import load_session


REAL_OPT = Path(__file__).resolve().parents[1] / "artifacts/public/validation/ORCA-6.1.1-macOS-arm64/optfreq/job.out"


class LogCalculationImportTests(unittest.TestCase):
    def test_cli_load_preserves_reported_parameters_for_a_real_optimization(self):
        session = load_session(REAL_OPT)
        spec = session.calculation
        self.assertEqual((spec.method, spec.basis, spec.job_type, spec.cores, spec.maxcore_mb),
                         ("B3LYP", "def2-SVP", "OPT_FREQ", 1, 500))
        self.assertEqual(session.log_report.settings_for_job("").calculation, spec)


@unittest.skipUnless(find_spec("PySide6"), "requires Qt")
class NewFrameTaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_trajectory_button_transfers_selected_frame_without_resetting_parameters(self):
        from orcaview.application.session import Session
        from orcaview.core.models import CalculationSpec
        from orcaview.gui.main_window import MainWindow
        from orcaview.io.xyz import parse_xyz

        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "reaction.xyz"
            xyz = "2\nfirst\nH 0 0 0\nH 0 0 .72\n"
            path.write_text(xyz + "2\nsecond\nH 0 0 0\nH 0 0 .91\n", encoding="utf-8")
            window = MainWindow()
            self.addCleanup(window.close)
            spec = CalculationSpec(method="HF", basis="STO-3G", job_type="OPT", cores=3, maxcore_mb=2048)
            charged = replace(parse_xyz(xyz), charge=1, multiplicity=2)
            original = window.session = Session(charged, spec)
            window._load_controls()
            window.open_file_path(path)
            viewer = window._trajectory_dialog
            viewer.frame_number.setValue(2)
            viewer.preview.use_frame_button.click()
            task, = getattr(self.app, "_frame_task_windows", ())
            try:
                self.assertIs(window.session, original)
                self.assertTrue(viewer.isVisible())
                self.assertEqual(task.session.calculation, spec)
                self.assertEqual(task.session.molecule.atoms[1].z, .91)
                self.assertEqual((task.session.molecule.charge, task.session.molecule.multiplicity), (1, 2))
                provenance = task.session.document.head.provenance
                self.assertEqual(dict(provenance.parameters)["trajectory_frame"], "2")
                self.assertEqual(provenance.parents[0].path_hint, str(path.resolve()))
                self.assertTrue(provenance.parents[0].sha256)
                self.assertIs(task.workspace_tabs.currentWidget(), task.input_page)
            finally:
                task.dirty = False
                task.close()

    def test_opened_log_loads_the_form_and_a_frame_can_carry_subsequent_edits(self):
        from orcaview.gui.main_window import MainWindow

        window = MainWindow()
        self.addCleanup(window.close)
        window.open_file_path(REAL_OPT)
        window._read_future.result(timeout=10)
        window._finish_read()
        window.dirty = False
        self.assertEqual(window.method.currentData(), "B3LYP")
        self.assertEqual(window.basis.currentData(), "def2-SVP")
        self.assertEqual(window.job.currentData(), "OPT_FREQ")
        self.assertEqual(window.cores.value(), 1)
        self.assertEqual(window.maxcore.value(), 500)
        window.maxcore.setValue(768)
        panel = window.foundation_panel
        panel.curve_button.click()
        curve = panel._curve_dialog
        curve._show_frame(1)
        curve.preview.use_frame_button.click()
        task, = self.app._frame_task_windows
        try:
            self.assertEqual(task.session.calculation, window.session.calculation)
            self.assertEqual(task.maxcore.value(), 768)
            self.assertEqual(task.session.molecule.atoms, curve.preview.viewport.molecule.atoms)
            self.assertIsNone(task.session.log_report)
            self.assertTrue(curve.isVisible())
            self.assertIsNotNone(window.session.log_report)
        finally:
            task.dirty = False
            task.close()
            window.dirty = False
