"""Exercise the shared molecule camera through its toolbar and mouse gestures."""

import math
import os
import unittest

from orcaview.core.models import Atom, Molecule
from orcaview.gui.view_orientation import in_frame

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QPoint, QPointF, QRect, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QLabel, QPushButton, QStyle, QStyleOptionSpinBox, QWidget
    from orcaview.gui.main_window import MainWindow
except ModuleNotFoundError as exc:
    if not (exc.name and exc.name.startswith("PySide6")):
        raise
    MainWindow = None


AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def orientation(viewport):
    return tuple(viewport.camera_transform(*axis) for axis in AXES)


@unittest.skipIf(MainWindow is None, "requires Qt")
class ViewControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = MainWindow()
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.close_window)
        self.views = (self.window.viewport, self.window.foundation_panel.viewport)

    def close_window(self):
        self.window.dirty = False
        self.window.close()

    def click(self, name):
        button = self.window.findChild(QPushButton, name)
        self.assertIsNotNone(button, name)
        self.assertTrue(button.isVisible(), name)
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)

    def assert_vector(self, actual, expected):
        for observed, target in zip(actual, expected):
            self.assertAlmostEqual(observed, target, places=8)

    def test_toolbar_frames_align_and_separators_mark_function_groups(self):
        reset = self.window.view_toolbar.findChild(QPushButton, "resetView")
        row = reset.parentWidget()

        def rect(widget):
            self.assertTrue(widget.isVisible(), widget.objectName())
            return QRect(widget.mapTo(row, QPoint()), widget.size())

        axes = [rect(row.findChild(QPushButton, f"viewAlong{axis}")) for axis in "XYZ"]
        rotation = [rect(row.findChild(QPushButton, name)) for name in (
            "rotateLeft", "rotateRight", "rotateForward", "rotateBackward", "rotateUp", "rotateDown",
        )]
        angle = rect(row.findChild(QDoubleSpinBox, "rotationAngle"))
        bounds = rect(row.findChild(QLabel, "rotationAngleRange"))
        reset_rect = rect(reset)
        for control in [*axes, *rotation, angle]:
            self.assertEqual((control.top(), control.height()), (reset_rect.top(), reset_rect.height()))
        for button in [*axes, *rotation]:
            self.assertEqual(button.width(), button.height())

        gaps = [right.left() - left.right() - 1 for left, right in zip(rotation, rotation[1:])]
        axis_gap = axes[1].left() - axes[0].right() - 1
        self.assertEqual(gaps[::2], [axis_gap] * 3)
        self.assertGreater(min(gaps[1::2]), axis_gap)
        dividers = sorted((rect(widget) for widget in row.findChildren(QWidget, "viewControlSeparator")),
                          key=QRect.left)
        boundaries = ((reset_rect, axes[0]), (axes[-1], rotation[0]), (rotation[-1], angle))
        self.assertEqual(len(dividers), len(boundaries))
        for (left, right), divider in zip(boundaries, dividers):
            self.assertLess(left.right(), divider.left())
            self.assertLess(divider.right(), right.left())
        self.assertLess(angle.right(), bounds.left())
        self.assertLessEqual(abs(angle.center().y() - bounds.center().y()), 1)

    def test_rotation_buttons_show_distinct_icons_with_accessible_names(self):
        controls = self.window.findChild(QWidget, "rotationControls")
        buttons = controls.findChildren(QPushButton)
        self.assertEqual(len(buttons), 6)
        rendered = []
        names = set()
        for button in buttons:
            with self.subTest(button=button.objectName()):
                self.assertTrue(button.isVisible())
                self.assertEqual(button.text(), "")
                self.assertTrue(button.accessibleName().strip())
                self.assertTrue(button.toolTip().strip())
                self.assertNotIn(button.accessibleName(), names)
                names.add(button.accessibleName())
                image = button.icon().pixmap(button.iconSize()).toImage()
                self.assertFalse(image.isNull())
                self.assertGreater(len({image.pixel(x, y) for y in range(image.height())
                                        for x in range(image.width())}), 1)
                self.assertNotIn(image, rendered)
                rendered.append(image)

    def test_numeric_cursor_only_covers_digits_and_blank_clicks_still_edit(self):
        angle = self.window.findChild(QDoubleSpinBox, "rotationAngle")
        bounds = self.window.findChild(QLabel, "rotationAngleRange")
        self.assertTrue(bounds.isVisible())
        self.assertEqual(bounds.text(), "0–360°")
        angle.setValue(angle.maximum())
        editor = angle.lineEdit()
        self.assertGreater(editor.width(), editor.fontMetrics().horizontalAdvance(editor.displayText()) + 3)
        angle.setValue(15)

        def hover(widget, point):
            QTest.mouseMove(self.window.windowHandle(), widget.mapTo(self.window, point))

        for field in (angle, self.window.cores):
            with self.subTest(field=field.objectName()):
                field.setFixedWidth(160)
                if field is self.window.cores:
                    self.window.inspector_dock.widget().ensureWidgetVisible(field)
                field.setFocus()
                self.app.processEvents()
                editor = field.lineEdit()
                editor.setCursorPosition(0)
                editor.repaint()
                caret = editor.cursorRect()
                y = caret.center().y()
                first = caret.center().x() + editor.fontMetrics().horizontalAdvance(editor.text()[0]) // 2
                blank = QPoint(editor.width() - 4, y)
                hover(editor, QPoint(first, y))
                self.assertEqual(editor.cursor().shape(), Qt.CursorShape.IBeamCursor)
                if field.suffix():
                    unit = first + editor.fontMetrics().horizontalAdvance(field.cleanText())
                    hover(editor, QPoint(unit, y))
                    self.assertEqual(editor.cursor().shape(), Qt.CursorShape.ArrowCursor)
                hover(editor, blank)
                self.assertEqual(editor.cursor().shape(), Qt.CursorShape.ArrowCursor)
                QTest.mouseClick(editor, Qt.MouseButton.LeftButton, pos=blank)
                field.selectAll()
                QTest.keyClicks(field, "27")
                QTest.keyClick(field, Qt.Key.Key_Return)
                self.assertEqual(field.value(), 27)
                option = QStyleOptionSpinBox()
                field.initStyleOption(option)
                up = field.style().subControlRect(QStyle.CC_SpinBox, option, QStyle.SC_SpinBoxUp, field)
                hover(field, up.center())
                self.assertEqual((field.childAt(up.center()) or field).cursor().shape(), Qt.CursorShape.ArrowCursor)
                QTest.mouseClick(field, Qt.MouseButton.LeftButton, pos=up.center())
                self.assertEqual(field.value(), 27 + field.singleStep())

    def test_axis_buttons_align_the_active_view_without_moving_the_molecule(self):
        head = self.window.session.document.head
        preview = self.window.input_preview.toPlainText()
        pages = ((self.window.input_page, self.window.viewport),
                 (self.window.design_panel, self.window.design_panel.viewport),
                 (self.window.foundation_panel, self.window.foundation_panel.viewport))
        for page, viewport in pages:
            self.window.workspace_tabs.setCurrentWidget(page)
            self.app.processEvents()
            inactive = [(other, orientation(other)) for _, other in pages if other is not viewport]
            viewport.zoom, viewport._pan = 1.8, QPointF(-11, 7)
            for button, expected in (("viewAlongX", (AXES[2], AXES[0], AXES[1])),
                                     ("viewAlongY", ((-1, 0, 0), AXES[2], AXES[1])),
                                     ("viewAlongZ", AXES)):
                with self.subTest(page=page, button=button):
                    viewport.rotate_view("x", 43)
                    self.click(button)
                    self.assertEqual(orientation(viewport), expected)
                    self.assertEqual((viewport.zoom, viewport._pan), (1.8, QPointF(-11, 7)))
                    for other, unchanged in inactive:
                        self.assertEqual(orientation(other), unchanged)
        self.assertIs(self.window.session.document.head, head)
        self.assertEqual(self.window.input_preview.toPlainText(), preview)

    def test_six_buttons_apply_typed_degrees_to_the_active_page(self):
        angle = self.window.findChild(QDoubleSpinBox, "rotationAngle")
        self.assertIsNotNone(angle)
        self.assertEqual(angle.value(), 15)
        self.assertIn("°", angle.suffix())
        angle.setFocus()
        angle.selectAll()
        QTest.keyClicks(angle, "22" + angle.locale().decimalPoint() + "5")
        QTest.keyClick(angle, Qt.Key.Key_Return)
        self.assertEqual(angle.value(), 22.5)

        sine, cosine = math.sin(math.pi / 8), math.cos(math.pi / 8)
        directions = (
            ("rotateLeft", AXES[2], (-sine, 0, cosine)),
            ("rotateRight", AXES[2], (sine, 0, cosine)),
            ("rotateForward", AXES[1], (0, cosine, sine)),
            ("rotateBackward", AXES[1], (0, cosine, -sine)),
            ("rotateUp", AXES[0], (cosine, sine, 0)),
            ("rotateDown", AXES[0], (cosine, -sine, 0)),
        )
        head = self.window.session.document.head
        preview = self.window.input_preview.toPlainText()
        pages = ((self.window.input_page, self.window.viewport),
                 (self.window.design_panel, self.window.design_panel.viewport),
                 (self.window.foundation_panel, self.window.foundation_panel.viewport))
        for page, viewport in pages:
            self.window.workspace_tabs.setCurrentWidget(page)
            self.app.processEvents()
            inactive = [(other, orientation(other)) for _, other in pages if other is not viewport]
            for name, probe, expected in directions:
                with self.subTest(page=page, button=name):
                    self.click("resetView")
                    self.click(name)
                    self.assert_vector(viewport.camera_transform(*probe), expected)
                    for other, expected_orientation in inactive:
                        self.assertEqual(orientation(other), expected_orientation)
        self.assertIs(self.window.session.document.head, head)
        self.assertEqual(self.window.input_preview.toPlainText(), preview)

    def test_rotations_compose_about_screen_axes(self):
        self.window.findChild(QDoubleSpinBox, "rotationAngle").setValue(90)
        self.click("rotateUp")
        viewport = self.views[0]
        image = viewport.grab().toImage().scaled(viewport.size())
        # The +x shaft is red. A quarter turn moves it above the triad origin.
        x, y = image.width() - 48, image.height() - 52 - 16
        color = image.pixelColor(x, y).getRgb()[:3]
        self.assertTrue(all(abs(a - b) < 50 for a, b in zip(color, (172, 83, 76))), color)
        self.click("resetView")
        # Local +z points right after yaw, then up after screen-plane roll.
        self.click("rotateRight")
        self.click("rotateUp")
        self.assert_vector(self.views[0].camera_transform(*AXES[2]), AXES[1])
        self.click("rotateDown")
        self.click("rotateLeft")
        for actual, expected in zip(orientation(self.views[0]), AXES):
            self.assert_vector(actual, expected)

    def test_drag_pan_pick_double_click_and_reset(self):
        viewport = self.views[0]
        changes = []
        viewport.orientation_changed.connect(changes.append)
        head = self.window.session.document.head
        preview = self.window.input_preview.toPlainText()
        initial = tuple(viewport._projected)
        self.assertTrue(initial)
        anchor = viewport.rect().center()

        def drag(button, delta):
            QTest.mousePress(viewport, button, pos=anchor)
            QTest.mouseMove(viewport, anchor + delta)
            QTest.mouseRelease(viewport, button, pos=anchor + delta)
            viewport.repaint()

        drag(Qt.MouseButton.LeftButton, QPoint(36, 18))
        rotated = orientation(viewport)
        self.assertEqual(changes[-1], viewport.orientation_matrix())
        changes.clear()
        self.assertNotEqual(rotated, AXES)
        self.assertEqual(viewport.selected, [])
        rotated_positions = tuple(viewport._projected)
        shift = QPoint(39, -24)
        drag(Qt.MouseButton.RightButton, shift)
        self.assertEqual(orientation(viewport), rotated)
        self.assertEqual(viewport.selected, [])
        panned = tuple(viewport._projected)
        for (x, y, z, size), (old_x, old_y, old_z, old_size) in zip(panned, rotated_positions):
            self.assertAlmostEqual(x - old_x, shift.x())
            self.assertAlmostEqual(y - old_y, shift.y())
            self.assertEqual((z, size), (old_z, old_size))

        index = max(range(len(panned)), key=lambda i: panned[i][2])
        x, y = panned[index][:2]
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)))
        self.assertEqual(viewport.selected, [index])
        QTest.mouseDClick(viewport, Qt.MouseButton.LeftButton, pos=anchor)
        viewport.repaint()
        self.assertEqual(orientation(viewport), rotated)
        self.assertEqual(tuple(viewport._projected), panned)

        point = QPointF(anchor)
        wheel = QWheelEvent(point, viewport.mapToGlobal(point), QPoint(), QPoint(0, 120),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(viewport, wheel)
        self.assertGreater(viewport.zoom, 1.)
        self.assertEqual(changes, [])
        self.click("resetView")
        viewport.repaint()
        self.assertEqual(changes, [viewport.orientation_matrix()])
        self.assertEqual(orientation(viewport), AXES)
        self.assertEqual(tuple(viewport._projected), initial)
        self.assertIs(self.window.session.document.head, head)
        self.assertEqual(self.window.input_preview.toPlainText(), preview)

    def test_shared_orientation_includes_the_principal_frame_and_camera(self):
        view, source = self.views
        changes = []
        view.orientation_changed.connect(changes.append)
        tilted = Molecule("N2", (Atom("N", -.4, -.25, -.3), Atom("N", .4, .25, .3)))
        view.set_molecule(tilted)
        self.assertEqual(changes, [])
        self.assertNotEqual(view._frame, AXES)
        source.rotate_view("x", 34)
        source.rotate_view("y", -18)
        view.copy_orientation_from(source)
        for coords in ((2., 3., -4.), (-.3, .8, .7)):
            self.assert_vector(in_frame(changes[-1], *coords), source.transform(*coords))

        for action in (lambda: view.view_along("y"), lambda: view.rotate_view("z", 37), view.fit):
            changes.clear()
            action()
            self.assertEqual(changes, [view.orientation_matrix()])
            for atom in tilted.atoms:
                coords = (atom.x, atom.y, atom.z)
                self.assert_vector(in_frame(changes[0], *coords), view.transform(*coords))
