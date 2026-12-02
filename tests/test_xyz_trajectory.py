"""Multi-frame XYZ files can be browsed without replacing the current design."""

from importlib.util import find_spec
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from orcaview.application.structure_import import (
    OpenedStructure, OpenedTrajectory, PeriodicFile, open_file_format, read_structure_file,
)
from orcaview.cli_io import load_session
from orcaview.core.units import BOHR_IN_ANGSTROM


WATER_PATH = (
    "3\nCoordinates from ORCA-job water E -74.952637314905\nO 0 0 0\nH 0 0 1.1\nH 0 1 -0.22\n\n"
    "3\nCoordinates from ORCA-job water E -74.963790410122\nO 0 0 0.045425\nH 0 0 0.993808\nH 0 1 -0.16\n"
)


class TrajectoryFileTests(unittest.TestCase):
    def test_orca_allxyz_image_separator_and_file_order(self):
        with TemporaryDirectory() as temporary:
            file = Path(temporary, "saved frames.dat")
            first, second = WATER_PATH.split("\n\n")
            file.write_text(f"{first}\n>\n{second}>\n", encoding="utf-8")
            self.assertEqual(open_file_format(file), "xyz")
            result = read_structure_file(file)
            self.assertIsInstance(result, OpenedTrajectory)
            self.assertEqual([f.record.molecule.atoms[0].z for f in result.frames], [0., .045425])

    def test_multiframe_and_single_frame_use_the_same_opening_route(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary, "water_trj.xyz")
            path.write_text(WATER_PATH, encoding="utf-8")
            trajectory = read_structure_file(path)
            self.assertIsInstance(trajectory, OpenedTrajectory)
            self.assertEqual(len(trajectory.frames), 2)
            self.assertIn("-74.963790410122", trajectory.frames[1].comment)
            self.assertAlmostEqual(trajectory.frames[1].record.molecule.atoms[0].z, 0.045425)
            self.assertEqual(load_session(path, allow_trajectory=True), trajectory)
            with self.assertRaisesRegex(ValueError, "orcaview gui"):
                load_session(path)
            path.write_text(WATER_PATH.split("\n\n")[0], encoding="utf-8")
            self.assertIsInstance(read_structure_file(path), OpenedStructure)
            for suffix in (".trj", ".allxyz", "_IRC_Full_trj.xyz"):
                alias = Path(temporary, "reaction" + suffix)
                alias.write_bytes(path.read_bytes())
                self.assertIsInstance(read_structure_file(alias), OpenedStructure)

    def test_renamed_trajectories_route_by_content_before_other_formats(self):
        with TemporaryDirectory() as temporary:
            for name in ("reaction", "reaction.dat", "reaction.LOG", "reaction.json", "reaction.gbw"):
                with self.subTest(name=name):
                    path = Path(temporary, name)
                    path.write_text(WATER_PATH, encoding="utf-8-sig")
                    self.assertEqual(open_file_format(path), "xyz")
                    self.assertEqual(len(load_session(path, allow_trajectory=True).frames), 2)

    def test_each_frame_has_its_own_metadata_and_periodic_confirmation(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary, "two.log")
            path.write_text(
                '1\nProperties=Z:I:1:pos:R:3:extra:R:1 units=bohr\n8 0 0 2 0\n'
                '1\nLattice="8 0 0 0 8 0 0 0 8" pbc="T T T"\nO 0 0 2\n', encoding="utf-8")
            confirmation = read_structure_file(path)
            self.assertIsInstance(confirmation, PeriodicFile)
            self.assertEqual(open_file_format(path, confirmation.raw), "xyz")
            first, second = read_structure_file(path, confirmation).frames
            self.assertAlmostEqual(first.record.molecule.atoms[0].z, 2 * BOHR_IN_ANGSTROM)
            self.assertEqual(second.record.molecule.atoms[0].z, 2)
            self.assertTrue(second.record.removed_periodicity)
            path.write_text(WATER_PATH + "3\nIncomplete\nO 0 0 0\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "too few coordinate rows"):
                read_structure_file(path)


@unittest.skipUnless(find_spec("PySide6"), "requires Qt")
class TrajectoryFileUiTests(unittest.TestCase):
    def test_opening_and_scrubbing_a_trajectory_preserves_the_document(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from orcaview.gui.main_window import MainWindow
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as temporary:
            path = Path(temporary, "water frames")
            path.write_text(WATER_PATH, encoding="utf-8")
            window = MainWindow()
            self.addCleanup(window.close)
            window.show()
            session = window.session
            from PySide6.QtCore import QMimeData, QUrl
            from orcaview.gui.file_drop import _document_paths
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(path))])
            self.assertEqual(_document_paths(mime), (path,))
            with patch.object(window, "_guard_discard", side_effect=AssertionError("Trajectory is read-only")):
                window.open_file_path(path)
            app.processEvents()
            dialog = window._trajectory_dialog
            self.assertTrue(dialog.isVisible())
            self.assertIs(window.workspace_tabs.currentWidget(), window.foundation_panel)
            self.assertEqual(dialog.preview.viewport.molecule.atoms[0].z, 0)
            dialog.frame_number.setValue(2)
            self.assertEqual(dialog.slider.value(), 2)
            self.assertAlmostEqual(dialog.preview.viewport.molecule.atoms[0].z, 0.045425)
            self.assertIs(window.session, session)
