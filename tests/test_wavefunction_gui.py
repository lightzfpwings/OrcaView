"""Exercise wavefunction analysis through the Orbitals panel and its export controls."""

import json
import gc
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from orcaview.application.structure_import import read_structure_file

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    import numpy as np
    from PySide6.QtCore import QCoreApplication, QEvent, QTimer
    from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton
    from orcaview.gui.orbital_panel import OrbitalPanel
    from orcaview.gui.wavefunction_analysis import WavefunctionDialog
except ModuleNotFoundError as exc:
    if exc.name != "numpy" and not exc.name.startswith("PySide6"):
        raise
    QApplication = None


EXAMPLES = Path(__file__).resolve().parents[1] / "examples/orbitals"


@unittest.skipUnless(QApplication, "Requires Qt and NumPy")
class WavefunctionGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        # Release earlier tests' unparented Qt wrappers on their owning thread.
        gc.collect()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def dispose(self, widget):
        if isinstance(widget, OrbitalPanel):
            widget.shutdown()
        else:
            widget.reject()
        widget.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def dialog(self, name):
        opened = read_structure_file(EXAMPLES / name)
        view = WavefunctionDialog(opened.orbitals, opened.source.path_hint)
        self.addCleanup(self.dispose, view)
        return view

    def finish(self, view):
        while view._future is not None:
            view._finish(wait=True)

    def test_launch_from_active_wavefunction_and_exclude_cube(self):
        panel = OrbitalPanel()
        self.addCleanup(self.dispose, panel)
        data = read_structure_file(EXAMPLES / "OH.molden.input")
        panel.set_source(data.source, data.orbitals)
        panel.finish_for_capture()
        opened = []
        def close_active_dialog():
            dialog = self.app.activeModalWidget()
            if isinstance(dialog, WavefunctionDialog):
                opened.append((dialog.wave, dialog.viewport.transform(1., 0., 0.)))
                dialog.reject()
        QTimer.singleShot(0, close_active_dialog)
        panel.analysis_button.click()
        self.assertEqual(opened[0][0], data.orbitals)
        np.testing.assert_allclose(opened[0][1], panel.viewport.transform(1., 0., 0.), atol=1e-10)
        self.assertFalse(panel.analysis_button.isHidden())
        data = read_structure_file(EXAMPLES / "water-homo.cube")
        panel.set_source(data.source, data.cube_grid)
        panel.finish_for_capture()
        self.assertTrue(panel.analysis_button.isHidden())

    def test_compute_surface_charge_and_nbo_exports(self):
        dlg = self.dialog("formaldehyde.molden.input")
        dlg.show()
        axis = dlg.findChild(QPushButton, "viewAlongZ")
        with TemporaryDirectory() as temp:
            for index, suffix in enumerate(("cube", "csv", "json")):
                dlg.tabs.setCurrentIndex(index)
                self.assertEqual(axis.isVisible(), index != 1)
                dlg.calculate.click()
                self.finish(dlg)
                self.assertTrue(dlg.save.isEnabled(), dlg.status.text())
                path = Path(temp) / ("result." + suffix)
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                    dlg.save.click()
                    self.finish(dlg)
                if index == 0:
                    self.assertTrue(dlg.viewport.surface.faces)
                    dlg.viewport.rotate_view("y", 45)
                    axis.click()
                    self.assertEqual(dlg.viewport.camera_transform(0, 0, 1), (0, 0, 1))
                    self.assertEqual(read_structure_file(path).cube_grid.grid.shape, dlg.cube.grid.shape)
                    dlg.level.setValue(.5)
                    self.finish(dlg)
                    self.assertTrue(dlg.viewport.surface.faces)
                elif index == 1:
                    self.assertEqual(dlg.pop_table.rowCount(), 4)
                    self.assertIn("spin", path.read_text())
                    dlg.method.setCurrentIndex(dlg.method.findData("lowdin"))
                    self.assertFalse(dlg.save.isEnabled())
                else:
                    self.assertTrue(dlg.viewport.surface.faces)
                    self.assertAlmostEqual(json.loads(path.read_text())["total_electrons"], 16)
                    dlg.bond_view.setCurrentIndex(dlg.bond_view.findData("e2"))
                    self.assertGreater(dlg.bond_table.rowCount(), 0)
                    self.assertIsNone(dlg.viewport.surface)

    def test_input_capabilities_and_cancel_after_change(self):
        dlg = self.dialog("OH.unso.molden.input")
        self.assertEqual(dlg.field.currentData(), "spin-density")
        self.assertFalse(dlg.field.model().item(dlg.field.findData("elf")).isEnabled())
        dlg.calculate.click()
        dlg.tabs.setCurrentIndex(1)
        self.assertIsNone(dlg._future)
        dlg.calculate.click()
        self.finish(dlg)
        self.assertIn("1.05040", dlg.pop_table.item(0, 2).text())
        self.assertEqual(dlg.pop_table.item(0, 1).text(), "—")
        dlg.tabs.setCurrentIndex(2)
        self.assertFalse(dlg.calculate.isEnabled())
        uno = self.dialog("OH.uno.molden.input")
        self.assertEqual(uno.field.currentData(), "density")
        self.assertFalse(uno.field.model().item(uno.field.findData("spin-density")).isEnabled())

    def test_esp_surface_levels_colors_exports_and_new_field_units(self):
        dlg = self.dialog("formaldehyde.molden.input")
        dlg.field.setCurrentIndex(dlg.field.findData("surface-esp"))
        self.assertFalse(dlg.legend.isHidden())
        self.assertAlmostEqual(dlg.level.value(), .001)
        self.assertAlmostEqual(dlg.padding.value(), 3.)
        dlg.spacing.setValue(.35)
        dlg.calculate.click()
        self.finish(dlg)
        mapped = dlg.viewport.surface
        self.assertTrue(mapped.potential, dlg.status.text())
        self.assertIn("Eh/e", dlg.field_info.text())
        dlg.color_limit.setValue(.08)
        self.assertIsNone(dlg._future)
        self.assertIs(dlg.viewport.surface.potential, mapped.potential)
        self.assertEqual(dlg.viewport.surface.color_limit, .08)
        self.assertIn("0.08", dlg.red_mark.text())
        dlg.level.setValue(.002)
        self.finish(dlg)
        self.assertNotEqual(len(dlg.viewport.surface.vertices), len(mapped.vertices))
        with TemporaryDirectory() as temp:
            out = Path(temp)/"esp.ply"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(out), "")):
                dlg.save.click()
                self.finish(dlg)
            self.assertIn("electron_density_isovalue_e_per_bohr3 0.002", out.read_text())
        for key, unit in (("charge-density","e/bohr³"), ("density-laplacian","e/bohr⁵"), ("esp","Eh/e")):
            dlg.field.setCurrentIndex(dlg.field.findData(key))
            self.assertTrue(dlg.legend.isHidden())
            self.assertIsNone(dlg.esp_surface)
            dlg.calculate.click()
            self.finish(dlg)
            self.assertIn(unit, dlg.field_info.text())
        panel = OrbitalPanel()
        self.addCleanup(self.dispose, panel)
        panel.set_source(None, dlg.cube)
        panel.finish_for_capture()
        self.assertEqual(panel.level_unit.text(), "Eh/e")
        self.assertIn("ESP", panel.table.item(0, 0).text())
        self.assertAlmostEqual(panel.level.value(), .03)
        uno = self.dialog("OH.uno.molden.input")
        self.assertTrue(uno.field.model().item(uno.field.findData("surface-esp")).isEnabled())
        self.assertFalse(uno.field.model().item(uno.field.findData("alpha-density")).isEnabled())

    def test_signed_esp_colors_are_interpolated_on_each_renderer(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage, QPainter
        from orcaview.gui.orbital_gpu import create_renderer
        from orcaview.gui.orbital_raster import OrbitalRaster
        from orcaview.results.orbital_surface import OrbitalSurface

        view = self.dialog("OH.molden.input").viewport
        center = (0., 0., 0.)
        mesh = OrbitalSurface(((-1,-1,0), (1,-1,0), (1,1,0), (-1,1,0)), ((0,1,2,3,1),), False,
                              ((0.,0.,1.),)*4, (-.1,.1,.1,-.1), .05)
        view.set_surface(mesh)
        view._center = center
        axes = ((1.,0.,0.), (0.,1.,0.), (0.,0.,1.))
        camera = (axes, 40., 60., 50., 120, 100, 1.)
        vector = QImage(120, 100, QImage.Format.Format_ARGB32_Premultiplied)
        vector.fill(Qt.GlobalColor.transparent)
        with QPainter(vector) as painter:
            view._draw_surface(painter, 40., 60., 50., axes)
        images = [vector, OrbitalRaster(mesh,center).render(center,*camera,view._rgba_table)]
        gpu = create_renderer()
        if gpu:
            self.addCleanup(gpu.close)
            images.append(gpu.render(mesh,center,2.,*camera,view._phase_rgba))
        for image in images:
            red, pink, zero, blue = (image.pixelColor(x, 46) for x in (28,48,60,90))
            self.assertGreater(red.red()-red.blue(), 110)
            self.assertGreater(pink.blue(), red.blue()+20)
            self.assertGreater(min(zero.red(),zero.green(),zero.blue()), 220)
            self.assertGreater(blue.blue()-blue.red(), 95)
