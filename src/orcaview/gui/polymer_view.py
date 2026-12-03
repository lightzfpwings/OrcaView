"""A separately framed polymer view oriented by the Design camera."""

import math

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication

from orcaview.gui.backbone_cartoon import draw_backbone
from orcaview.gui.design_picking import MoleculeEditView, polymer_wheel_zoom
from orcaview.gui.sketch_paint import SKETCH_PAPER
from orcaview.gui.view_orientation import CARTESIAN_AXES, in_frame
from orcaview.i18n import tr


class PolymerView(MoleculeEditView):
    atom_clicked = Signal(int)
    atom_shift_clicked = Signal(int)
    delete_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("designPolymerView")
        self.setAccessibleName(tr("Polymer backbone"))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(210, 220)
        self.style = "ribbon"
        self.orientation = CARTESIAN_AXES
        self.selected = []
        self.clear()
        self._radius = 1.
        self.fit()

    def clear(self):
        self._points = self._view_xyz = {}
        self._strands = ()
        self._elements = self._ligand_bonds = self._dot_atoms = ()
        self._chain_colors = {}
        self._press = None
        self._track_hover(None)

    def set_structure(self, molecule, roles, strands, chain_colors, ligand_bonds, orientation, *, fit):
        atoms = {i: atom for i, (atom, role) in enumerate(zip(molecule.atoms, roles)) if role != "S"}
        coords = {i: (a.x, a.y, a.z) for i, a in atoms.items()}
        center = tuple(sum(axis) / len(coords) for axis in zip(*coords.values()))
        self._points = {i: tuple(x - c for x, c in zip(point, center)) for i, point in coords.items()}
        self._radius = max(1., max((math.hypot(*p) for p in self._points.values()), default=0.) + .5)
        self._elements = {i: atom.element for i, atom in atoms.items()}
        self._strands, self._chain_colors, self._ligand_bonds = strands, chain_colors, ligand_bonds
        self._dot_atoms = sorted(atoms.keys() - {i for strand in strands for i in strand})
        self.orientation = orientation
        self._project_orientation()
        self._press = None
        if fit:
            self.fit()

    def set_style(self, style):
        self.style = style
        self.update()

    def set_orientation(self, orientation):
        if orientation != self.orientation:
            self.orientation = orientation
            self._project_orientation()

    def _project_orientation(self):
        self._view_xyz = {i: in_frame(self.orientation, *p) for i, p in self._points.items()}
        self.update()

    def fit(self):
        self.set_framing(1., 0., 0.)

    def set_framing(self, zoom, x, y):
        if not .3 <= zoom <= 8 or not all(map(math.isfinite, (x, y))):
            raise ValueError("Use a polymer zoom from 0.3 to 8 and finite pan offsets")
        self.zoom = zoom
        self._offset = QPointF(x, y)
        self.update()

    def _scale(self):
        size = min(self.width(), self.height())
        return self.zoom * (size - min(30., .2 * size)) / (2. * self._radius)

    def _origin(self):
        return QPointF(self.width() / 2, self.height() / 2) + self._offset

    def atom_position(self, index):
        x, y, _ = self._view_xyz[index]
        return self._origin() + QPointF(x, -y) * self._scale()

    def _target_at(self, point):
        best = (36., math.inf, -1)
        position = point - self._origin()
        scale = self._scale()
        for i, (x, y, z) in self._view_xyz.items():
            distance = (position.x() - x * scale) ** 2 + (position.y() + y * scale) ** 2
            best = min(best, (distance, -z, i))
        return (best[2],) if best[2] >= 0 else ()

    def wheelEvent(self, event):
        event.accept()
        zoom = polymer_wheel_zoom(self.zoom, event)
        self._offset += (event.position() - self._origin()) * (1. - zoom / self.zoom)
        self.zoom = zoom
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.position()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not event.buttons():
            self._track_hover(event.position())

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            super().mouseReleaseEvent(event)
            return
        moved = (event.position() - self._press).manhattanLength() >= QApplication.startDragDistance()
        self._press = None
        if not moved and (target := self._target_at(event.position())):
            signal = self.atom_shift_clicked if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else self.atom_clicked
            signal.emit(target[0])

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_requested.emit()
        else:
            super().keyPressEvent(event)

    def has_exportable_structure(self):
        return bool(self._points)

    def paint_structure(self, painter):
        if not self.has_exportable_structure():
            return
        painter.save()
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            color = QColor("#596368")
            painter.setPen(QPen(color, 1.4))
            for bond in self._ligand_bonds:
                painter.drawLine(self.atom_position(bond.a), self.atom_position(bond.b))
            painter.setPen(Qt.PenStyle.NoPen)
            for i in self._dot_atoms:
                painter.setBrush(self._chain_colors.get(i, color))
                painter.drawEllipse(self.atom_position(i), 2.4, 2.4)
            draw_backbone(painter, self.style, self._strands, self._view_xyz, self._elements,
                          self._chain_colors, self._scale(), self._origin())
        finally:
            painter.restore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), SKETCH_PAPER)
        self.paint_structure(painter)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#8D435D"), 1.4))
        painter.setBrush(QColor(250, 241, 244, 220))
        for i in (set(self.selected) | set(self._refresh_hover())) & self._points.keys():
            painter.drawEllipse(self.atom_position(i), 4.6, 4.6)
