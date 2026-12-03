"""Qt painting and export for projected molecular structures."""

import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QRadialGradient, QRegion

from orcaview.appearance import MODEL_LABELS
from orcaview.gui.bond_drawing import bond_half_width, draw_bond, ring_center
from orcaview.gui.view_orientation import AXIS_COLORS, CARTESIAN_AXES, ORBIT_RADIANS_PER_PIXEL, orbit
from orcaview.i18n import tr


_CANVAS = QColor("#FFFDFA")
_ACCENT = QColor("#904359")
_STICK = QColor("#829093")
_MUTED = QColor("#70635F")
_FALLBACK_ATOM = QColor("#aa88bb")
STICK_RADIUS = 0.13
_MOTION_PREVIEW_ATOMS = 256


class ViewportDrawing:
    """Render projected molecular geometry, labels and selection overlays."""

    def paint_structure(self, painter, *, positions=None):
        """Paint the current molecular projection in widget coordinates."""
        if not self.has_exportable_structure():
            return
        scale, projected = self._project_atoms(positions=positions)
        painter.save()
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setBackgroundMode(Qt.BGMode.TransparentMode)
            font = self.font()
            # Keep labels in viewport pixels even when printing to a high-DPI device.
            font.setPixelSize(self.fontInfo().pixelSize())
            painter.setFont(font)
            self._draw_molecule(painter, scale, projected)
        finally:
            painter.restore()

    def _stick_half_width(self, bond, scale):
        model = self.appearance.model
        if model == "ball-and-stick":
            atoms = self.molecule.atoms
            weight = .062 if "H" in (atoms[bond.a].element, atoms[bond.b].element) else .083
            radius = max(.7, weight * scale * self.appearance.bond_scale)
        elif model == "stick":
            radius = max(.7, STICK_RADIUS * scale * self.appearance.bond_scale)
        else:
            radius = max(.5, .85 * self.appearance.bond_scale)
        return radius if bond.order == 1 else max(.6, radius * .52)

    def _supports_motion_preview(self):
        return (self.molecule is not None and len(self.molecule.atoms) >= _MOTION_PREVIEW_ATOMS
                and self.appearance.model in ("ball-and-stick", "space-filling")
                and self.population_map is None and not self.labels)

    def _draw_molecule(self, painter, scale, projected, selection_labels=(), hover=(), *, preview=False):
        atoms = self.molecule.atoms
        population = self.population_map
        colored = population is not None and population.style.color_atoms
        numeric_labels = population is not None and population.style.labels
        colors = population.colors if colored else [self._colors.get(atom.element, _FALLBACK_ATOM) for atom in atoms]
        model = self.appearance.model
        bond_region = QRegion() if numeric_labels else None
        if model != "space-filling":
            points = [QPointF(x, y) for x, y, z, radius in projected]
            draw_as_ball_and_stick = model == "ball-and-stick"
            ordinary_lines = {}
            for bond in self.visual_bonds:
                stick = self._stick_half_width(bond, scale)
                start, end = points[bond.a], points[bond.b]
                highlighted = hover == (bond.a, bond.b)
                if preview and not highlighted and bond.order == 1 and bond.style == "plain":
                    ordinary_lines.setdefault(stick, []).append(QLineF(start, end))
                    continue
                if numeric_labels or highlighted:
                    span = end - start
                    length = math.hypot(span.x(), span.y())
                    width = 2 * bond_half_width(bond.order, bond.style, 2 * stick, 3.1 * stick, length)
                    if numeric_labels and length >= .01:
                        # Include rounded caps, antialiased edges and any hover outline.
                        pad = width / 2 + (7 if highlighted else 2)
                        along = span * (pad / length)
                        across = QPointF(-along.y(), along.x())
                        hull = QPolygonF([start - along + across, end + along + across,
                                          end + along - across, start - along - across])
                        bond_region |= QRegion(hull.toPolygon())
                if highlighted:
                    for extra, color in ((10, QColor(46, 161, 203, 75)), (5, QColor("#368FB2"))):
                        painter.setPen(QPen(color, width + extra, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                        painter.drawLine(start, end)
                draw_bond(painter, start, end, bond.order, bond.style,
                          _STICK if draw_as_ball_and_stick else colors[bond.a],
                          2 * stick, 3.1 * stick, shaded=draw_as_ball_and_stick,
                          end_ink=None if draw_as_ball_and_stick else colors[bond.b],
                          clearance=(projected[bond.a][3] + 1, projected[bond.b][3] + 1),
                          interior=ring_center(self._aromatic_paths.get(bond), points))
            for stick, lines in ordinary_lines.items():
                painter.setPen(QPen(_STICK, 2 * stick, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLines(lines)
        width, height = self.width(), self.height()
        for index in sorted(range(len(atoms)), key=lambda i: projected[i][2]):
            x, y, z, size = projected[index]
            if preview and not (-size - 9 <= x <= width + size + 9 and -size - 9 <= y <= height + size + 9):
                continue
            color = colors[index]
            if hover == (index,):
                outer = size + 8
                halo = QRadialGradient(QPointF(x, y), outer)
                halo.setColorAt(size / outer, QColor("#277FAB"))
                halo.setColorAt((size + 3) / outer, QColor(52, 165, 215, 185))
                halo.setColorAt(1, QColor(52, 165, 215, 0))
                painter.setBrush(halo)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QPointF(x, y), outer, outer)
            if preview or model in ("stick", "wireframe"):
                painter.setBrush(color)
                painter.setPen(QPen(_MUTED, .7) if colored and color.lightness() > 215 else Qt.PenStyle.NoPen)
            else:
                gradient = QRadialGradient(QPointF(x - size * 0.28, y - size * 0.36), size * 1.47)
                gradient.setColorAt(0, color.lighter(110))
                gradient.setColorAt(0.42, color)
                gradient.setColorAt(0.78, color.darker(114))
                gradient.setColorAt(1, color.darker(140))
                painter.setBrush(gradient)
                painter.setPen(QPen(color.darker(128), 0.8))
            painter.drawEllipse(QPointF(x, y), size, size)
            if colored and population.values[index] is None:
                mark = min(5., max(2., size * .55))
                painter.setPen(QPen(QColor("#333333"), 1.5))
                painter.drawLine(QPointF(x-mark, y-mark), QPointF(x+mark, y+mark))
                painter.drawLine(QPointF(x-mark, y+mark), QPointF(x+mark, y-mark))
            if self.labels and not numeric_labels and index not in selection_labels:
                painter.setPen(_MUTED)
                painter.drawText(QPointF(x + size + 5, y - size - 2), "{}{}".format(atoms[index].element, index + 1))
        if population is not None:
            population.draw_annotations(painter, self, projected, self.labels, selection_labels, bond_region)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), _CANVAS)
        if not self.has_exportable_structure():
            return
        atoms = self.molecule.atoms
        scale, self._projected = self._project_atoms()
        if self._fragment_rows and self._dragged:
            delta = self._last - self._press
            if self._button == Qt.MouseButton.LeftButton:
                cx, cy, cz, _ = (sum(values) / len(self._fragment_rows)
                                 for values in zip(*(self._projected[i] for i in self._fragment_rows)))
                yaw, pitch = delta.x() * ORBIT_RADIANS_PER_PIXEL, delta.y() * ORBIT_RADIANS_PER_PIXEL
                for i in self._fragment_rows:
                    x, y, z, radius = self._projected[i]
                    rx, ry, rz = orbit((x - cx) / scale, (cy - y) / scale, z - cz, yaw, pitch)
                    self._projected[i] = (cx + rx * scale, cy - ry * scale, cz + rz, radius)
            else:
                for i in self._fragment_rows:
                    x, y, z, radius = self._projected[i]
                    self._projected[i] = (x + delta.x(), y + delta.y(), z, radius)
        numeric_labels = self.population_map is not None and self.population_map.style.labels
        selection_labels = set(self.selected) if self.labels or numeric_labels else ()
        moving = self._zoom_preview.isActive() or (
            self._dragged and not self._box_select and self._fragment_rows is None)
        self._draw_molecule(painter, scale, self._projected, selection_labels, self._refresh_hover(),
                            preview=moving and self._supports_motion_preview())
        # Table selection may address an atom behind another in this projection.
        if self.selected:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(_ACCENT, 2))
            group_selection = self.design_selection and len(self.selected) > 2
            metrics = painter.fontMetrics()
            for position, index in enumerate(self.selected):
                x, y, _, radius = self._projected[index]
                painter.drawEllipse(QPointF(x, y), radius + 4, radius + 4)
                if numeric_labels or (group_selection and not self.labels):
                    continue
                label = f"{atoms[index].element}{index + 1}"
                width = metrics.horizontalAdvance(label)
                label_x = x + radius + 7
                label_y = y - radius - metrics.descent() - 5
                if len(self.selected) == 2:
                    # Put the labels outside the measured span, even on short bonds.
                    other_x, other_y = self._projected[self.selected[1 - position]][:2]
                    if other_x > x:
                        label_x = x - radius - 7 - width
                    if other_y < y - 1:
                        label_y = y + radius + metrics.ascent() + 5
                label_x = max(4, min(label_x, self.width() - width - 4))
                label_y = max(metrics.ascent() + 4, min(label_y, self.height() - metrics.descent() - 4))
                bounds = metrics.boundingRect(label).translated(round(label_x), round(label_y))
                painter.fillRect(bounds.adjusted(-2, -1, 2, 1), _CANVAS)
                painter.drawText(QPointF(label_x, label_y), label)
            if group_selection:
                selection_text = tr("{count} atoms selected", count=len(self.selected))
            else:
                names = ", ".join(f"{atoms[index].element}{index + 1}" for index in self.selected)
                selection_text = tr("Selected  ") + names
            painter.setPen(_ACCENT)
            painter.drawText(self.width() - 18 - painter.fontMetrics().horizontalAdvance(selection_text),
                             26, selection_text)
        painter.setPen(_MUTED)
        model = tr(MODEL_LABELS[self.appearance.model])
        if self._result_view:
            painter.drawText(18, 26, model)
            painter.drawText(18, 47, self._point_group_label)
        else:
            painter.drawText(18, 26, tr("Geometry  /  Å     ·     {model}", model=model))
            painter.drawText(18, 47, self.symmetry_label)
        self._draw_axes(painter)
        if self._box_select and self._dragged:
            painter.setPen(QPen(_ACCENT, 1, Qt.PenStyle.DashLine))
            fill = QColor(_ACCENT)
            fill.setAlpha(30)
            painter.setBrush(fill)
            painter.drawRect(QRectF(self._press, self._last).normalized())

    def _draw_axes(self, painter):
        # Rotate axis labels with the camera to keep orientations unambiguous.
        origin = QPointF(self.width() - 48, self.height() - 52)
        axes = zip(CARTESIAN_AXES, "xyz", AXIS_COLORS)
        directions = [(self.camera_transform(*vector), label, QColor(color)) for vector, label, color in axes]
        end_on = None
        for (x, y, z), label, color in sorted(directions, key=lambda axis: axis[0][2]):
            offset = QPointF(33 * x, -33 * y)
            end = origin + offset
            length = math.hypot(offset.x(), offset.y())
            if length < 5:
                # Positive axis nearly normal to the screen. Draw its end-on
                # symbol last so the other two shafts cannot hide its center.
                end_on = (z, label, color)
                continue
            direction = offset / length
            head_length = min(8.0, length * 0.8)
            base = end - direction * head_length
            wing = QPointF(-direction.y(), direction.x()) * (head_length * 0.5)
            painter.setPen(QPen(color, 2))
            painter.drawLine(origin, base)
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(QPolygonF([end, base + wing, base - wing]))
            self._draw_axis_label(painter, end + direction * 8, label, color)
        if end_on is not None:
            z, label, color = end_on
            painter.setPen(QPen(color, 1.4))
            painter.setBrush(_CANVAS)
            painter.drawEllipse(origin, 5, 5)
            if z > 0:
                painter.setBrush(color)
                painter.drawEllipse(origin, 1.5, 1.5)
            else:
                for slope in (-1, 1):
                    diagonal = QPointF(2, slope * 2)
                    painter.drawLine(origin - diagonal, origin + diagonal)
            # The other two axes are nearly orthogonal. Put the label in the
            # opposite quadrant, outside both shafts.
            free = QPointF(-sum(v[0] for v, name, _ in directions if name != label),
                           sum(v[1] for v, name, _ in directions if name != label))
            self._draw_axis_label(painter, origin + free * 10, label, color)

    @staticmethod
    def _draw_axis_label(painter, center, label, color):
        painter.setPen(color)
        painter.drawText(QRectF(center.x() - 6, center.y() - 10, 12, 20),
                         Qt.AlignmentFlag.AlignCenter, label)
