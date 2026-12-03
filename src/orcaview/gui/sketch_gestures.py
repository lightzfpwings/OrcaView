"""Mouse and keyboard gestures for the molecular sketch editor."""

import math

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtWidgets import QApplication

from orcaview.core.geometry import connected_component
from orcaview.gui.design_picking import MoleculeEditView


class SketchGestures(MoleculeEditView):
    """Translate pointer gestures into edits using the canvas's geometry and signals."""

    def cancel_gesture(self):
        self._start = self._pressed = self._drag = self._bond_tip = None
        self._fragment = self._button = self._rotation_center = None
        self._box = None
        self._can_box = self._append_box = False
        self._track_hover(None)
        self.update()

    def mousePressEvent(self, event):
        if self._start is not None:
            return
        alt = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
        if self.molecule is not None and (event.button() == Qt.MouseButton.LeftButton
                                          or alt and event.button() == Qt.MouseButton.RightButton):
            self.setFocus()
            self._track_hover(None)
            self._button = event.button()
            self._press_tool = self.tool
            self._start = event.position()
            self._press_target = self._target_at(self._start, fragment=alt)
            if alt:
                self._press_target = self.selected[-1:] or self._press_target
                self._fragment = (connected_component(self._full_bonds, self._press_target[0])
                                  if self._press_target else frozenset())
                if self._button == Qt.MouseButton.LeftButton and self._fragment:
                    self._rotation_center = (sum((self._raw_positions[i] for i in self._fragment), QPointF())
                                             / len(self._fragment))
            self._pressed = self._press_target[0] if len(self._press_target) == 1 else None
            self._can_box = not alt and self.tool == "select" and not self._press_target
            self._append_box = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._start is None:
            if not event.buttons():
                self._track_hover(event.position())
            return
        if not event.buttons() & self._button or self.tool != self._press_tool:
            self.cancel_gesture()
            return
        delta = event.position() - self._start
        if (delta.manhattanLength() < QApplication.startDragDistance()
                and self._drag is None and self._bond_tip is None and self._box is None):
            return
        if self._fragment is not None:
            if self._fragment:
                self._drag = delta
        elif self._can_box:
            self._box = QRectF(self._start, event.position()).normalized()
        elif self._pressed is not None and self.tool == "select":
            self._drag = delta
        elif self._pressed is not None and self.tool == "bond":
            self._track_hover(event.position())
            if self.bond_order:
                self._bond_tip = event.position()
        self.update()

    def _rotation_degrees(self, delta):
        start = self._start - self._rotation_center
        if math.hypot(start.x(), start.y()) < 8:
            # At the pivot there is no initial radial direction.
            return .7 * (delta.x() - delta.y())
        end = start + delta
        cross = start.y() * end.x() - start.x() * end.y()
        return math.degrees(math.atan2(cross, QPointF.dotProduct(start, end)))

    def mouseReleaseEvent(self, event):
        if self._start is None or event.button() != self._button:
            return
        start, index, fragment = self._start, self._pressed, self._fragment
        delta = event.position() - start
        moved = delta.manhattanLength() >= QApplication.startDragDistance()
        degrees = self._rotation_degrees(delta) if self._rotation_center is not None else None
        box_select = self._can_box and (moved or self._box is not None)
        append = self._append_box or bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        self.cancel_gesture()
        if self.tool != self._press_tool:
            return
        if fragment is not None:
            if moved and fragment:
                if degrees is None:
                    scale = self._scale()
                    self.fragment_moved.emit(self._press_target[0], delta.x() / scale, -delta.y() / scale)
                elif len(fragment) > 1 and abs(degrees) > 1e-10:
                    self.fragment_rotated.emit(self._press_target[0], degrees)
        elif box_select:
            rect = QRectF(start, event.position()).normalized()
            positions = self._atom_positions()
            indices = [i for i in self._visible_indices if rect.contains(positions[i])]
            self.box_selected.emit(indices, append)
        elif moved:
            if self.tool == "select" and index is not None:
                self.atom_moved.emit(index, *self._offset_xyz(index, delta))
            elif self.tool == "bond" and index is not None:
                other = self._hit_atom(event.position(), self._atom_positions())
                if other is not None and other != index:
                    self.bond_clicked.emit(index, other)
                elif other is None and self.bond_order:
                    pos = self._offset_xyz(index, event.position() - self.atom_position(index))
                    self.bond_to_space.emit(index, *pos)
        elif index is not None and self.tool == "select" and event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.atom_shift_clicked.emit(index)
        elif index is not None:
            fixed = self.mapToGlobal(self.atom_position(index)) if self.tool == "hydrogen" else None
            self.atom_clicked.emit(index)
            if fixed is not None:
                # Showing or clearing a diagnostic resizes the sketch. Keep
                # the target at its old screen point for successive H clicks.
                delta = self.atom_position(index) - self.mapFromGlobal(fixed)
                scale = self._scale()
                self._center = (self._center[0] + delta.x() / scale, self._center[1] - delta.y() / scale)
                self.update()
        elif len(self._press_target) == 2:
            self.bond_clicked.emit(*self._press_target)
        else:
            anchor = self.selected[-1] if self.selected else None
            self.space_clicked.emit(*self._xyz(event.position(), anchor))
        self._track_hover(self.mapFromGlobal(event.globalPosition()))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self._start is not None:
            self.cancel_gesture()
        elif event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_requested.emit()
        else:
            super().keyPressEvent(event)

    def event(self, event):
        if event.type() in (QEvent.Type.UngrabMouse, QEvent.Type.FocusOut, QEvent.Type.Hide,
                            QEvent.Type.WindowDeactivate) and getattr(self, "_start", None) is not None:
            self.cancel_gesture()
        return super().event(event)
