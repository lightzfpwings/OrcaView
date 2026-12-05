"""The frame action creates an independent input with the selected settings and coordinates."""

from dataclasses import replace
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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

    def test_frame_preserves_its_printed_ion_state_after_editing_the_composition(self):
        from orcaview.application.result_frames import select_result_frame
        from orcaview.application.session import Session
        from orcaview.cli_io import session_from_result_frame
        from orcaview.core.models import Atom, Molecule
        from orcaview.gui.main_window import MainWindow

        original = load_session(REAL_OPT)
        settings = replace(original.log_report.input_settings[0], charge=1, multiplicity=2)
        report = replace(original.log_report, input_settings=(settings,))
        current = Session(Molecule("Helium", (Atom("He", 0, 0, 0),)), replace(original.calculation, maxcore_mb=640),
                          log_report=report)
        window = MainWindow()
        self.addCleanup(window.close)
        window.session = current
        window.foundation_panel.set_log_report(report)
        frame = select_result_frame(report, 1)
        molecule, spec = window._frame_task_settings(frame)
        cli = session_from_result_frame(current, 1)
        self.assertEqual((molecule.charge, molecule.multiplicity), (1, 2))
        self.assertEqual(molecule, cli.molecule)
        self.assertEqual(spec, cli.calculation)
        self.assertEqual(spec.maxcore_mb, 640)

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
        panel = window.foundation_panel
        self.assertIs(window.workspace_tabs.currentWidget(), panel)
        self.assertAlmostEqual(panel.viewport.molecule.atoms[0].z, -.009906)
        energy = window.session.document.dataset(panel._dataset_id)
        self.assertEqual(energy.values, (-76.321268537024,))
        self.assertEqual(energy.geometry, panel.selected_snapshot.ref)
        panel.curve_button.click()
        curve = panel._curve_dialog
        self.assertEqual(curve.table.currentRow(), 3)
        curve._show_frame(curve.table.rowCount() - 1)
        self.assertEqual(curve.preview.viewport.molecule.atoms, panel.viewport.molecule.atoms)
        curve.close()
        panel.continue_input_button.click()
        self.assertIs(window.workspace_tabs.currentWidget(), window.input_page)
        self.assertIs(window.tabs.currentWidget(), window.input_preview)
        self.assertAlmostEqual(window.viewport.molecule.atoms[0].z, -.009906)
        self.assertEqual(window.method.currentData(), "B3LYP")
        self.assertEqual(window.basis.currentData(), "def2-SVP")
        self.assertEqual(window.job.currentData(), "OPT_FREQ")
        self.assertEqual(window.cores.value(), 1)
        self.assertEqual(window.maxcore.value(), 500)
        window.maxcore.setValue(768)
        window.workspace_tabs.setCurrentWidget(panel)
        panel.curve_button.click()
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

    def test_partial_native_log_populates_input_and_exports_original_property_request(self):
        from PySide6.QtWidgets import QFileDialog
        from orcaview.application.project import load_project, save_project
        from orcaview.gui.main_window import MainWindow

        window = MainWindow()
        self.addCleanup(window.close)
        path = REAL_OPT.parents[2] / "results-0.1.0a12/nmr/water-shield.out"
        with TemporaryDirectory() as tmp:
            log = Path(tmp, "prior.log")
            log.write_bytes(path.read_bytes())
            window.open_file_path(log)
            window._read_future.result(timeout=10)
            window._finish_read()
            self.addCleanup(setattr, window, "dirty", False)
            self.assertIs(window.workspace_tabs.currentWidget(), window.foundation_panel)
            window.foundation_panel.continue_input_button.click()
            self.assertIs(window.workspace_tabs.currentWidget(), window.input_page)
            self.assertEqual((window.method.currentData(), window.basis.currentData(),
                              window.scf_convergence.currentData()), ("HF", "def2-SVP", "TightSCF"))
            window.cores.setValue(3)
            native = window.input_preview.toPlainText()
            self.assertIn("NMR", native)
            self.assertIn("%eprnmr", native)
            self.assertIn("nprocs 3", native)
            output = Path(tmp, "next.inp")
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(output), "")):
                window.export_input()
            self.assertEqual(output.read_text(), native)
            with patch("orcaview.gui.main_window.edit_native_input") as edit:
                window.log_native_button.click()
                self.assertEqual(edit.call_args.args, (window, native))
            project = Path(tmp, "continue.oview.json")
            save_project(window.session, project)
            log.unlink()
            window.open_result_session(load_project(project), mark_dirty=False, project_path=project)
            window.foundation_panel.continue_input_button.click()
            self.assertIs(window.workspace_tabs.currentWidget(), window.input_page)
            self.assertEqual(window.input_preview.toPlainText(), native)
            window.job.setCurrentIndex(window.job.findData("OPT"))
            self.assertIn("Opt", window.input_preview.toPlainText())
            self.assertEqual(window.session.calculation.method, "HF")
            self.assertEqual(window.session.calculation.cores, 3)

    def test_compound_open_uses_the_chosen_jobs_own_structure_and_controls(self):
        from PySide6.QtWidgets import QInputDialog
        from orcaview.gui.main_window import MainWindow
        from orcaview.application.project import load_project, save_project

        window = MainWindow()
        self.addCleanup(window.close)
        self.addCleanup(setattr, window, "dirty", False)
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "compound.out")
            def section(job, route, distance, cores):
                deck = [f"! {route}", f"%pal nprocs {cores} end", "%maxcore 768", "* xyz 0 1",
                        "H 0 0 0", "H 0 0 1.0", "*", "****END OF INPUT****"]
                echo = "\n".join(f"| {n}> {row}" for n, row in enumerate(deck, 1))
                return (f"COMPOUND JOB {job}\nINPUT FILE\n{echo}\nCARTESIAN COORDINATES (ANGSTROEM)\n"
                        f"---------------------\nH 0 0 0\nH 0 0 {distance}\n\nNumber of atoms .... 2\n"
                        "FINAL SINGLE POINT ENERGY -1\n")
            path.write_text(section(1, "HF STO-3G SP", .75, 2) + section(2, "PBE def2-TZVP Opt", .88, 5))
            with patch.object(QInputDialog, "getItem", return_value=("Job 2", True)) as choose:
                window.open_file_path(path)
                window._read_future.result(timeout=10)
                window._finish_read()
                choose.assert_not_called()
                self.assertIs(window.workspace_tabs.currentWidget(), window.foundation_panel)
                window.foundation_panel.continue_input_button.click()
                window._read_future.result(timeout=10)
                window._finish_read()
                choose.assert_called_once()
            self.assertIs(window.workspace_tabs.currentWidget(), window.input_page)
            self.assertEqual((window.method.currentData(), window.basis.currentData(), window.job.currentData(),
                              window.cores.value(), window.maxcore.value()), ("PBE", "def2-TZVP", "OPT", 5, 768))
            self.assertEqual(window.session.molecule.atoms[1].z, .88)
            self.assertTrue(window.foundation_panel.showing_independent_log)
            project = Path(tmp, "chosen.oview.json")
            save_project(window.session, project)
            path.unlink()
            restored = load_project(project)
            self.assertEqual(restored.calculation, window.session.calculation)
            self.assertEqual(restored.molecule, window.session.molecule)

    def test_independent_summary_can_continue_with_its_own_structure_and_settings(self):
        from orcaview.gui.main_window import MainWindow
        from orcaview.gui.result_import import read_summary_view

        window = MainWindow()
        self.addCleanup(window.close)
        self.addCleanup(setattr, window, "dirty", False)
        original = window.session
        window._show_summary(REAL_OPT, read_summary_view(REAL_OPT, "OPT_FREQ"))
        self.assertIs(window.session, original)
        window.foundation_panel.continue_input_button.click()
        window._read_future.result(timeout=10)
        window._finish_read()
        self.assertIs(window.workspace_tabs.currentWidget(), window.input_page)
        self.assertEqual(window.job.currentData(), "OPT_FREQ")
        self.assertAlmostEqual(window.session.molecule.atoms[0].z, -.009906)
