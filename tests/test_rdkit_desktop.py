"""Exercise the desktop RDKit file-open choices and CLI write protection."""

from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

from orcaview.application.project import load_project
from orcaview.application.structure_import import read_structure_file
from orcaview.cli import main

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialogButtonBox
    from orcaview.gui.main_window import MainWindow
    from orcaview.gui.rdkit_open_dialog import RDKitOpenDialog
except ModuleNotFoundError as exc:
    if not (exc.name and exc.name.startswith("PySide6")):
        raise
    QApplication = None


FIXTURE = Path(__file__).with_name("fixtures") / "rdkit_collection.rdkit"


@unittest.skipUnless(QApplication, "requires Qt")
class RDKitDesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        prefs = patch.dict(os.environ, ORCAVIEW_CONFIG_DIR=str(root / "preferences"))
        prefs.start()
        self.addCleanup(prefs.stop)
        self.source = root / "化学 模型.json"
        self.source.write_bytes(FIXTURE.read_bytes())
        self.window = MainWindow()
        self.window.show()
        self.addCleanup(self.close_window)
        self.app.processEvents()

    def close_window(self):
        self.window.dirty = False
        self.window.close()

    def open_dialog(self, *, record=None, optimize=False, accept=True):
        observations = []
        errors = []
        timer = QTimer(self.window)

        def choose():
            dialog = self.app.activeModalWidget()
            if not isinstance(dialog, RDKitOpenDialog):
                return
            timer.stop()
            observations.append((dialog.options, dialog.records.count()))
            if record is not None:
                dialog.records.setCurrentIndex(dialog.records.findData(record))
            if optimize:
                dialog.optimize.click()
            action = QDialogButtonBox.StandardButton.Open if accept else QDialogButtonBox.StandardButton.Cancel
            buttons = dialog.findChild(QDialogButtonBox)
            button = buttons.button(action) if buttons else None
            if button is None:
                errors.append(f"Missing button: {action}")
                dialog.reject()
            else:
                button.click()

        timer.timeout.connect(choose)
        timer.start(10)
        with patch.object(self.window, "_error", side_effect=errors.append):
            self.window.open_file_path(self.source)
            self.assertIsNotNone(self.window._read_future)
            self.assertFalse(self.window.open_file_action.isEnabled())
            deadline = monotonic() + 8
            while not self.window.open_file_action.isEnabled() and monotonic() < deadline:
                QTest.qWait(10)
        timer.stop()
        self.assertTrue(self.window.open_file_action.isEnabled())
        self.assertEqual(observations, [((1, False), 4)])
        self.assertEqual(errors, [])
        self.assertEqual(self.source.read_bytes(), FIXTURE.read_bytes())

    def test_default_opens_first_record_without_optimizing(self):
        self.open_dialog()
        self.assertEqual(self.window.session.molecule, read_structure_file(FIXTURE).record.molecule)
        self.assertEqual(self.window.session.source_path, str(self.source.resolve()))
        self.assertIs(self.window.workspace_tabs.currentWidget(), self.window.input_page)
        self.assertNotIn("geometry_optimization", dict(self.window.session.document.head.provenance.parameters))

    def test_a_different_record_preserves_its_existing_3d_coordinates(self):
        self.open_dialog(record=2)
        self.assertEqual(self.window.session.molecule, read_structure_file(FIXTURE, rdkit_record=2).record.molecule)

    def test_cancel_preserves_the_current_session(self):
        initial = self.window.session
        self.open_dialog(record=4, optimize=True, accept=False)
        self.assertIs(self.window.session, initial)

    @unittest.skipUnless(find_spec("openbabel"), "requires Open Babel")
    def test_opt_in_runs_3d_preoptimization_before_showing_the_new_structure(self):
        self.open_dialog(optimize=True)
        molecule = self.window.session.molecule
        self.assertEqual(molecule.bonds, read_structure_file(FIXTURE).record.molecule.bonds)
        self.assertGreater(max(abs(atom.z) for atom in molecule.atoms), .1)
        parameters = dict(self.window.session.document.head.provenance.parameters)
        self.assertIn(parameters.get("geometry_optimization"), ("Open Babel MMFF94", "Open Babel UFF"))


class RDKitCLIOutputTests(unittest.TestCase):
    def invoke(self, *arguments):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main(list(map(str, arguments)))
        return status, stdout.getvalue(), stderr.getvalue()

    def test_same_path_is_protected_and_an_independent_export_keeps_the_record(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "molecules.json"
            original = FIXTURE.read_bytes()
            source.write_bytes(original)
            status, _, error = self.invoke("project", source, "--rdkit-record", 2, "-o", source)
            self.assertEqual(status, 2)
            self.assertIn("distinct from the input", error)
            self.assertEqual(source.read_bytes(), original)

            target = Path(folder) / "selected.oview.json"
            self.assertEqual(self.invoke("project", source, "--rdkit-record", 2, "--no-optimize-3d", "-o", target),
                             (0, "", ""))
            self.assertEqual(load_project(target).molecule, read_structure_file(FIXTURE, rdkit_record=2).record.molecule)
            self.assertEqual(source.read_bytes(), original)
