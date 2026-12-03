"""Protein and DNA presentation through the visible Design controls."""

from importlib.util import find_spec
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from orcaview.application.document import MoleculeDocument
from orcaview.application.session import Session
from orcaview.application.structure_import import read_structure_file
from orcaview.core.models import Atom, Bond, CalculationSpec, Molecule

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QPoint, QPointF, QThreadPool, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QWheelEvent
    from PySide6.QtTest import QSignalSpy, QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from orcaview.gui.design_panel import DesignPanel
    from orcaview.gui.polymer_view import PolymerView
except ModuleNotFoundError as exc:
    if not exc.name.startswith("PySide6"):
        raise
    DesignPanel = None


def legacy_peptide():
    # Two peptide units without residue metadata, as in an older saved project.
    atoms = (Atom("N", -3.1, 0.5, 0.1), Atom("C", -1.9, -0.2, 0.4),
             Atom("C", -0.7, 0.6, 0.6), Atom("O", -0.6, 1.8, 0.7),
             Atom("N", 0.4, -0.2, 0.8), Atom("C", 1.7, 0.4, 1.0),
             Atom("C", 2.6, -0.1, -0.1), Atom("O", 2.3, -1.2, -0.5))
    bonds = (Bond(0, 1), Bond(1, 2), Bond(2, 3, 2), Bond(2, 4),
             Bond(4, 5), Bond(5, 6), Bond(6, 7, 2))
    return MoleculeDocument.from_molecule(Molecule("Peptide", atoms, bonds, bonds_explicit=True))


@unittest.skipUnless(DesignPanel, "requires Qt")
class DesignPolymerPresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.panel = DesignPanel()
        self.addCleanup(self.panel.close)
        self.panel.resize(1200, 640)
        self.panel.show()
        self.app.processEvents()

    def load(self, document):
        self.panel.set_document(document)
        self.app.processEvents()

    @unittest.skipUnless(find_spec("openbabel"), "requires the native PDB reader")
    def test_imported_protein_and_duplex_switch_styles_then_optimize_in_3d(self):
        from openbabel import pybel

        panel = self.panel
        with TemporaryDirectory() as directory:
            for label, sequence in (("protein", "AGST"), ("DNA", "ACGT")):
                with self.subTest(polymer=label):
                    # Exercise the same file reader and residue annotations used by Open.
                    path = Path(directory) / f"{label}.pdb"
                    pybel.readstring("fasta", f">{label}\n{sequence}\n").write("pdb", str(path))
                    document = read_structure_file(path).session(CalculationSpec()).document
                    original = document.head
                    self.load(document)
                    chooser, left = panel.polymer_display, panel.polymer_view
                    self.assertTrue(left.isVisible() and chooser.isVisible() and panel.viewport.isVisible())
                    self.assertFalse(panel.canvas.isVisible())
                    self.assertEqual(chooser.currentData(), "ribbon")
                    self.assertEqual(left.style, "ribbon")
                    ribbon = left.grab().toImage()
                    chooser.setCurrentIndex(chooser.findData("cartoon"))
                    self.assertEqual(left.style, "cartoon")
                    self.assertNotEqual(left.grab().toImage(), ribbon)
                    chooser.setCurrentIndex(chooser.findData("ribbon"))
                    self.assertEqual(left.grab().toImage(), ribbon)
                    self.assertIs(document.head, original)
                    self.assertFalse(panel.clean_2d.isEnabled())
                    self.assertTrue(panel.optimize_3d.isEnabled())
                    panel.optimize_3d.click()
                    self.assertTrue(QThreadPool.globalInstance().waitForDone(15000))
                    self.app.processEvents()
                    self.assertNotEqual(document.head.molecule.atoms, original.molecule.atoms, panel.status.text())
                    self.assertEqual(document.head.atom_ids, original.atom_ids)
                    self.assertEqual(document.head.parent, original.ref)
                    self.assertTrue(left.isVisible())

    def test_orbit_tracks_during_drag_and_right_pan_stays_in_the_right_view(self):
        document = legacy_peptide()
        head = document.head
        # A saved independent sketch can be flat even though the Cartesian structure is not.
        original = document.publish_revision(head.ref, head.molecule, head.atom_ids,
                                             sketch_xy=tuple((float(i), 0.) for i in range(len(head.atom_ids))))
        self.load(document)
        left, right = self.panel.polymer_view, self.panel.viewport
        self.assertTrue(left.isVisible())
        self.assertEqual(left.orientation, right.orientation_matrix())
        row = 0
        for style in ("ribbon", "cartoon"):
            with self.subTest(style=style):
                self.panel.polymer_display.setCurrentIndex(self.panel.polymer_display.findData(style))
                start = right.rect().center()
                end = start + QPoint(42, 31)
                home = left.atom_position(row)
                QTest.mousePress(right, Qt.MouseButton.LeftButton, pos=start)
                QTest.mouseMove(right, end)
                self.assertEqual(left.orientation, right.orientation_matrix())
                self.assertGreater((left.atom_position(row) - home).manhattanLength(), 1.)
                projected = right._project_atoms()[1]
                for index in (1, 6):
                    left_delta = left.atom_position(index) - left.atom_position(row)
                    right_delta = QPointF(*projected[index][:2]) - QPointF(*projected[row][:2])
                    direction_error = (left_delta / left_delta.manhattanLength()
                                       - right_delta / right_delta.manhattanLength())
                    self.assertLess(direction_error.manhattanLength(), 1e-8)
                QTest.mouseRelease(right, Qt.MouseButton.LeftButton, pos=end)
                self.assertEqual(left.orientation, right.orientation_matrix())
                rotated = left.atom_position(row)
                rendered = left.grab().toImage()
                before_pan = QPointF(*right._project_atoms()[1][row][:2])
                QTest.mousePress(right, Qt.MouseButton.RightButton, pos=start)
                QTest.mouseMove(right, end)
                QTest.mouseRelease(right, Qt.MouseButton.RightButton, pos=end)
                after_pan = QPointF(*right._project_atoms()[1][row][:2])
                self.assertLess((after_pan - before_pan - (end - start)).manhattanLength(), 1e-8)
                self.assertEqual(left.atom_position(row), rotated)
                self.assertEqual(left.grab().toImage(), rendered)
                self.assertIs(document.head, original)

    def test_visible_polymer_view_zooms_and_fits_independently(self):
        self.load(legacy_peptide())
        left, right = self.panel.polymer_view, self.panel.viewport
        focus = left.rect().center()
        positions = [left.atom_position(i) for i in (0, 6)]
        event = QWheelEvent(focus, left.mapToGlobal(focus), QPoint(), QPoint(0, 120),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(left, event)
        span = (positions[0] - positions[1]).manhattanLength()
        self.assertGreater((left.atom_position(0) - left.atom_position(6)).manhattanLength(), span)
        self.assertEqual(right.zoom, 1.)
        self.panel.findChild(QPushButton, "designFit").click()
        self.assertEqual([left.atom_position(i) for i in (0, 6)], positions)

    def test_backbone_cache_and_interactive_detail_keep_exports_independent(self):
        view = PolymerView()
        self.addCleanup(view.close)
        view.resize(480, 420)
        atoms = tuple(Atom("C", math.cos(i * .23) * 13, math.sin(i * .23) * 13, i * .35)
                      for i in range(110))
        view.set_structure(Molecule("Trace", atoms, bonds_explicit=True), "B" * len(atoms),
                           (tuple(range(len(atoms))),), {0: QColor("teal")}, (),
                           view.orientation, fit=True)
        with patch.object(view, "_paint_scene", wraps=view._paint_scene) as paint:
            original = view.grab().toImage()
            view.selected = [0]
            self.assertNotEqual(view.grab().toImage(), original)
            self.assertEqual(paint.call_count, 1)

            detail_ready = QSignalSpy(view._detail_timer.timeout)
            view.set_orientation(((1., 0., 0.), (0., 0., -1.), (0., 1., 0.)))
            preview = view.grab().toImage()
            self.assertTrue(paint.call_args.kwargs["simplified"])
            export = QImage(view.size(), QImage.Format.Format_ARGB32_Premultiplied)
            with QPainter(export) as painter:
                view.paint_structure(painter)
            self.assertFalse(paint.call_args.kwargs.get("simplified", False))

            self.assertTrue(detail_ready.wait(1000))
            self.assertNotEqual(view.grab().toImage(), preview)
            self.assertFalse(paint.call_args.kwargs["simplified"])

    def test_only_right_optimization_can_start_until_an_ordinary_molecule_is_loaded(self):
        panel = self.panel
        water = Session().document
        self.load(water)
        normal_hint = panel.clean_2d.toolTip()
        self.load(legacy_peptide())
        self.assertTrue(panel.clean_2d.isVisible())
        self.assertFalse(panel.clean_2d.isEnabled())
        self.assertTrue(panel.clean_2d.toolTip())
        self.assertNotEqual(panel.clean_2d.toolTip(), normal_hint)
        self.assertTrue(panel.optimize_3d.isEnabled())
        original = panel.editor.document.head
        with patch("orcaview.gui.design_panel.QThreadPool") as pool:
            queue = pool.globalInstance.return_value.start
            panel.clean_2d.click()
            panel._start_structure_job("2D")
            queue.assert_not_called()
            self.assertIs(panel.editor.document.head, original)
            panel.optimize_3d.click()
            queue.assert_called_once()
            self.assertEqual(queue.call_args.args[0].mode, "3D")
            self.assertIs(queue.call_args.args[0].snapshot, original)
            self.load(water)
            self.assertFalse(panel.polymer_view.isVisible() or panel.polymer_display.isVisible())
            self.assertTrue(panel.canvas.isVisible() and panel.clean_2d.isEnabled())
            self.assertEqual(panel.clean_2d.toolTip(), normal_hint)
            panel.clean_2d.click()
            self.assertEqual(queue.call_args.args[0].mode, "2D")
