"""Pointer gestures and picking for the molecular viewport."""

import math

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtWidgets import QApplication

from orcaview.core.geometry import connected_component
from orcaview.core.symmetry import rotation_axis_angle
from orcaview.gui.bond_drawing import bond_half_width
from orcaview.gui.design_picking import MoleculeEditView, distance_to_segment, polymer_wheel_zoom
from orcaview.gui.view_orientation import CARTESIAN_AXES, ORBIT_RADIANS_PER_PIXEL, orbit


class ViewportInteraction(MoleculeEditView):
    """Handle selection, camera gestures and edits against the projected geometry."""

    def _target_at(self, point, *, fragment=False):
        front = None
        px, py = point.x(), point.y()
        for i, (x, y, z, radius) in enumerate(self._projected):
            distance2 = (x - px) ** 2 + (y - py) ** 2
            if distance2 <= (radius + 5) ** 2:
                # A nearby sphere's picking margin must not mask a visible atom.
                hit = (self.design_selection and distance2 <= radius ** 2, z, i)
                if front is None or hit > front:
                    front = hit
        if front is not None:
            return (front[2],)
        if self.design_selection and self._button is None:
            modifiers = QApplication.keyboardModifiers()
            fragment = fragment or bool(modifiers & Qt.KeyboardModifier.AltModifier)
            if not fragment and modifiers & Qt.KeyboardModifier.ShiftModifier:
                return ()
        if (not self.design_selection or not (fragment or self._design_tool in ("select", "bond")) or self._box_select
                or self.appearance.model == "space-filling" or not self._projected):
            return ()
        scale = self._projection_scale()
        best = None
        for bond in self._editable_bonds:
            if fragment and not bond.is_covalent:
                continue
            x1, y1, z1, _ = self._projected[bond.a]
            x2, y2, z2, _ = self._projected[bond.b]
            miss, fraction, length = distance_to_segment(point, QPointF(x1, y1), QPointF(x2, y2))
            stick = self._stick_half_width(bond, scale)
            half_width = bond_half_width(bond.order, bond.style, 2 * stick, 3.1 * stick, length, fraction)
            if miss <= half_width + 5:
                hit = (miss, -(z1 + fraction * (z2 - z1)), bond.a, bond.b)
                if best is None or hit < best:
                    best = hit
        return best[2:] if best else ()

    def mousePressEvent(self, event):
        if self._button is None and event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            if self.design_selection:
                self.setFocus(Qt.FocusReason.MouseFocusReason)
                self._track_hover(None)
            self._button = event.button()
            self._press = self._last = event.position()
            self._dragged = False
            if self.design_selection:
                if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                    self._fragment_rows = frozenset()
                    if self.has_exportable_structure():
                        _, self._projected = self._project_atoms()
                        target = self.selected[-1:] or self._target_at(self._press, fragment=True)
                        if target:
                            self._fragment_anchor = target[0]
                            self._fragment_rows = connected_component(self.bonds, self._fragment_anchor)
                elif self._button == Qt.MouseButton.LeftButton:
                    self._box_select = (self._design_tool != "hydrogen"
                                        and bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))

    def mouseMoveEvent(self, event):
        if self._button is not None and event.buttons() & self._button:
            self._drag_to(event.position())
        elif self.design_selection and self._button is None and not event.buttons():
            self._track_hover(event.position())

    def _drag_to(self, position):
        if position == self._last:
            return
        displacement = position - self._press
        orbit = self._button == Qt.MouseButton.LeftButton and not self._box_select and self._fragment_rows is None
        if not self._dragged:
            threshold = QApplication.startDragDistance() if self._fragment_rows is not None else 5
            if displacement.manhattanLength() < threshold:
                return
            self._dragged = True
            if orbit:
                self._commit_orbit()
        if self._button == Qt.MouseButton.RightButton and self._fragment_rows is None:
            self._pan += position - self._last
        elif orbit:
            self.yaw = displacement.x() * ORBIT_RADIANS_PER_PIXEL
            self.pitch = displacement.y() * ORBIT_RADIANS_PER_PIXEL
            self.orientation_changed.emit(self.orientation_matrix())
        self._last = position
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != self._button:
            return
        self._drag_to(event.position())
        if self._fragment_rows is not None:
            delta = event.position() - self._press
            anchor = self._fragment_anchor
            rows, button = self._fragment_rows, self._button
            changed = bool(rows and self._dragged and not delta.isNull())
            self._end_gesture()
            if changed and button == Qt.MouseButton.LeftButton and len(rows) > 1:
                yaw, pitch = delta.x() * ORBIT_RADIANS_PER_PIXEL, delta.y() * ORBIT_RADIANS_PER_PIXEL
                rotation = tuple(zip(*(orbit(*axis, yaw, pitch) for axis in CARTESIAN_AXES)))
                screen_axis, angle = rotation_axis_angle(rotation)
                if screen_axis is not None:
                    world_axis = tuple(sum(a * b for a, b in zip(self.transform(*axis), screen_axis))
                                       for axis in CARTESIAN_AXES)
                    self.fragment_rotated.emit(anchor, world_axis, math.degrees(angle))
            elif changed and button == Qt.MouseButton.RightButton:
                # The inverse of the orthographic camera rotation is its
                # transpose. The depth component of a screen-plane drag is zero.
                scale = self._projection_scale()
                axes = (self.transform(*axis) for axis in CARTESIAN_AXES)
                xyz = tuple((x * delta.x() - y * delta.y()) / scale for x, y, _ in axes)
                self.fragment_moved.emit(anchor, *xyz)
        elif self._box_select and self._dragged:
            bounds = QRectF(self._press, event.position()).normalized()
            selected = set(self.selected)
            self.selected.extend(i for i, (x, y, _, _) in enumerate(self._projected)
                                 if i not in selected and bounds.contains(x, y))
            self._end_gesture()
            self.selection_changed.emit(list(self.selected))
        elif self._button == Qt.MouseButton.LeftButton and not self._dragged:
            self._click_point(event.position())
        else:
            self._end_gesture()
        if self.design_selection:
            self._track_hover(self.mapFromGlobal(event.globalPosition()))
        self.update()

    def _click_point(self, point):
        if self.has_exportable_structure():
            _, self._projected = self._project_atoms()
        target = self._target_at(point)
        additive = self._box_select
        tool = "select" if additive else self._design_tool
        self._end_gesture()
        if tool == "select":
            if len(target) == 2:
                self.selected = list(target)
            else:
                self._pick_atom(target[0] if target else None, additive)
            self.selection_changed.emit(list(self.selected))
        elif len(target) == 2:
            self.bond_targeted.emit(*target)
        elif target:
            index, = target
            fixed = self.mapToGlobal(QPointF(*self._projected[index][:2])) if tool == "hydrogen" else None
            previous = self.molecule
            self.atom_targeted.emit(index)
            if fixed is not None and self.molecule is not previous:
                pos = self.mapFromGlobal(fixed)
                _, self._projected = self._project_atoms((index, pos.x(), pos.y()))
        elif tool in ("atom", "ring", "bond"):
            self.space_targeted.emit(*self._world_at(point))

    def _pick_atom(self, index, additive):
        if index is None:
            if not additive:
                self.selected = []
            return
        if self.design_selection and not additive and len(self.selected) > 2:
            self.selected = [index]
        elif index in self.selected:
            self.selected.remove(index)
        elif additive:
            self.selected.append(index)
        else:
            self.selected = (self.selected + [index])[-2:]

    def _end_gesture(self):
        self._button = self._last = self._press = None
        self._dragged = self._box_select = False
        self._fragment_anchor = self._fragment_rows = None

    def event(self, event):
        if (event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease)
                and event.key() in (Qt.Key.Key_Shift, Qt.Key.Key_Alt) and self._hover_point is not None):
            self.update()
        if getattr(self, "_button", None) is not None and (
                event.type() in (QEvent.Type.UngrabMouse, QEvent.Type.FocusOut, QEvent.Type.Hide,
                                 QEvent.Type.WindowDeactivate) or event.type() == QEvent.Type.Resize
                and (self._box_select or self._fragment_rows is not None)):
            self._end_gesture()
            self.update()
        return super().event(event)

    def keyPressEvent(self, event):
        if self.design_selection and event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self._end_gesture()
            self.delete_requested.emit()
            event.accept()
        elif event.key() == Qt.Key.Key_Escape and (self._box_select or self._fragment_rows is not None):
            self._end_gesture()
            self.update()
            event.accept()
        else:
            super().keyPressEvent(event)

    def wheelEvent(self, event):
        if self._box_select or self._fragment_rows is not None:
            event.accept()
            return
        previous_zoom = self.zoom
        if self.polymer_zoom:
            zoom = polymer_wheel_zoom(self.zoom, event)
            if zoom != self.zoom:
                # Keep a detail in a large structure underneath the pointer.
                offset = event.position() - QPointF(self.width() / 2, self.height() / 2) - self._pan
                self._pan += offset * (1. - zoom / self.zoom)
                self.zoom = zoom
                _, self._projected = self._project_atoms()
        else:
            self.zoom = min(4.0, max(0.3, self.zoom * (1.12 if event.angleDelta().y() > 0 else 1 / 1.12)))
        if self.zoom != previous_zoom and self._supports_motion_preview():
            self._zoom_preview.start()
        self.update()
