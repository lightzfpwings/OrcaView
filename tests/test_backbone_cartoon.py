"""Residue guide points, camera geometry, depth and discontinuities in the polymer renderer."""

import math
import unittest

try:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QVector3D
    from orcaview.gui._cartoon_spine import strand_spine
    from orcaview.gui.backbone_cartoon import draw_backbone
except ModuleNotFoundError as exc:
    if not exc.name.startswith("PySide6"):
        raise
    QPointF = None


@unittest.skipIf(QPointF is None, "requires Qt painting")
class BackboneCartoonTests(unittest.TestCase):
    def image(self, mode, strands, coords, elements, colors):
        image = QImage(200, 200, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw_backbone(painter, mode, strands, coords, elements, colors, 8., QPointF(100., 100.))
        finally:
            painter.end()
        return image

    def test_alpha_guides_and_conformation_follow_the_molecular_coordinates(self):
        for shape in ("compact", "extended"):
            coords = []
            for k in range(9):
                angle = k * math.radians(100)
                alpha = (QVector3D(2.3*math.cos(angle), 2.3*math.sin(angle), 1.5*k)
                         if shape == "compact" else QVector3D(3.3*k, .85*(-1)**k, 0.))
                coords.extend((alpha - QVector3D(.8, .8, 0.), alpha, alpha + QVector3D(.8, .8, 0.)))
            elements = "NCC" * 9
            chain = list(range(len(coords)))
            for direction in (chain, chain[::-1]):
                sites, shapes, _, closed = strand_spine(direction, elements, coords)
                self.assertFalse(closed)
                self.assertEqual(sites, [0, *range(1, len(coords), 3), len(coords)-1])
                self.assertEqual(set(shapes.values()), {shape})
                self.assertEqual(len(shapes), 7)

    def test_both_modes_follow_rotation_and_preserve_missing_links(self):
        coords = [(-7, 0, 0), (-5, 1, 1), (-3, 0, 2), (3, 0, 0), (5, -1, 1), (7, 0, 2)]
        strands = ((0, 1, 2), (3, 4, 5))
        colors = dict.fromkeys(range(6), QColor("#367e80"))
        images = []
        for mode in ("ribbon", "cartoon"):
            image = self.image(mode, strands, coords, "CCCPCC", colors)
            self.assertFalse(image.pixelColor(100, 100).alpha())
            self.assertTrue(image.pixelColor(44, 100).alpha())
            rotated = self.image(mode, strands, [(-y, x, z) for x, y, z in coords], "CCCPCC", colors)
            self.assertFalse(rotated.pixelColor(44, 100).alpha())
            self.assertTrue(rotated.pixelColor(100, 156).alpha())
            images.append(image)
        self.assertNotEqual(images[0], images[1])

    def test_camera_depth_controls_crossing_color_in_both_modes(self):
        colors = {0: QColor("#d20f20"), 2: QColor("#1432da")}
        for mode in ("ribbon", "cartoon"):
            for z in (-2, 2):
                colors_at_crossing = []
                coords = [(-5, 0, z), (5, 0, z), (0, -5, 0), (0, 5, 0)]
                for strands in (((0, 1), (2, 3)), ((2, 3), (0, 1))):
                    color = self.image(mode, strands, coords, "CCCC", colors).pixelColor(100, 100)
                    colors_at_crossing.append(color.name())
                    self.assertGreater(color.alpha(), 240)
                    self.assertEqual(color.red() > color.blue(), z > 0)
                self.assertEqual(*colors_at_crossing)

    def test_camera_end_on_and_coincident_sites_remain_visible(self):
        for end_z in (0., 3.):
            coords = [(0, 0, 0), (0, 0, end_z)]
            for mode in ("ribbon", "cartoon"):
                image = self.image(mode, ((0, 1),), coords, "NC", {0: QColor("green")})
                self.assertGreater(image.pixelColor(100, 100).alpha(), 240)

    def test_cyclic_dna_uses_the_phosphates_as_guide_points(self):
        elements = "POCCCO" * 4
        xyz = [QVector3D(6*math.cos(i*math.tau/24), 6*math.sin(i*math.tau/24), 0.) for i in range(24)]
        strand = (*range(24), 0)
        sites, shapes, phosphates, closed = strand_spine(strand, elements, xyz)
        self.assertTrue(closed)
        self.assertEqual(sites, [0, 6, 12, 18])
        self.assertEqual(phosphates, set(sites))
        self.assertFalse(shapes)
        coords = [(p.x(), p.y(), p.z()) for p in xyz]
        image = self.image("cartoon", (strand,), coords, elements, {0: QColor("teal")})
        self.assertFalse(image.pixelColor(100, 100).alpha())
        for x, y in ((148, 100), (100, 52), (52, 100), (100, 148)):
            self.assertGreater(image.pixelColor(x, y).alpha(), 240)
