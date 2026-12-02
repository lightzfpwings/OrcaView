"""Paint bonded atoms, polymer traces and the active edit gesture on a sketch canvas."""

import math

from PySide6.QtCore import QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen, QTransform

from orcaview.gui.bond_drawing import bond_half_width, draw_bond, ring_center


SKETCH_PAPER = QColor("#FFFDF9")


def draw_sketch(canvas, painter, *, interactive):
    ink = QColor("#3E4141")
    positions = canvas._atom_positions()
    ink_lines = canvas._ink
    if interactive and canvas._drag is not None:
        raw = list(canvas._raw_positions)
        if canvas._rotation_center is not None:
            transform = QTransform().rotate(-canvas._rotation_degrees(canvas._drag))
            for index in canvas._fragment:
                offset = raw[index] - canvas._rotation_center
                raw[index] = canvas._rotation_center + transform.map(offset)
        else:
            for index in canvas._fragment or (canvas._pressed,):
                raw[index] = raw[index] + canvas._drag
        positions, ink_lines = canvas._trace_projection(raw)
    font = canvas.font()
    font.setPixelSize(17)
    font.setBold(True)
    painter.setFont(font)
    hover = canvas._refresh_hover() if interactive else ()
    selected_indices = set(canvas.selected) if interactive else set()
    label_indices = canvas._paint_order
    stroke, spacing = (1., 2.) if canvas._compact else (1.8, 4.2)
    if canvas._compact or canvas._chain_colors:
        focus = selected_indices.copy() if len(selected_indices) <= 2 else set()
        if len(hover) == 1:
            focus.add(hover[0])
        label_indices = [i for i in canvas._paint_order
                         if i in focus or (not canvas._compact and i not in canvas._chain_colors)]
    boxes, masks = {}, {}
    metrics = painter.fontMetrics()
    for i in label_indices:
        width = max(23, metrics.horizontalAdvance(canvas.molecule.atoms[i].element) + 7)
        p = positions[i]
        boxes[i] = QRectF(p.x() - width / 2, p.y() - 12, width, 24)
        masks[i] = QSizeF(width / 2 + 1, 13)
    dot_radius = max(1.1, min(2.8, .19 * canvas._scale()))
    painter.save()
    if not interactive and (canvas._ordinary_bonds or ink_lines) and boxes:
        # Cut the underlying bond layer away, including any unrelated bond
        # crossing a label. The holes retain the caller's actual background.
        labels = QPainterPath()
        labels.setFillRule(Qt.FillRule.WindingFill)
        for box in boxes.values():
            labels.addRoundedRect(box, 6, 6)
        visible = QPainterPath()
        visible.addRect(QRectF(canvas.rect()))
        painter.setClipPath(visible.subtracted(labels), Qt.ClipOperation.IntersectClip)
    for line in ink_lines:
        line.paint(painter, highlighted=hover in ((line.a, line.b), (line.b, line.a)))
    for bond in canvas._ordinary_bonds:
        if hover == (bond.a, bond.b):
            span = positions[bond.b] - positions[bond.a]
            width = bond_half_width(bond.order, bond.style, stroke, spacing, math.hypot(span.x(), span.y()))
            painter.setPen(QPen(QColor("#A2DCD7"), 2 * width + 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(positions[bond.a], positions[bond.b])
        draw_bond(painter, positions[bond.a], positions[bond.b], bond.order, bond.style, ink, stroke, spacing,
                  clearance=(masks.get(bond.a, dot_radius), masks.get(bond.b, dot_radius)),
                  interior=ring_center(canvas._aromatic_paths.get(bond), positions))
    painter.restore()
    if interactive and canvas._bond_tip is not None:
        draw_bond(painter, positions[canvas._pressed], canvas._bond_tip, canvas.bond_order, canvas.bond_style,
                  QColor("#9F5970"), 1.6, 4.2, clearance=(masks.get(canvas._pressed, dot_radius), 0))
    if canvas._compact or canvas._chain_colors:
        # Keep atoms and bonds visible beneath the focused element labels.
        colors = {"C": "#4C5353", "H": "#9BA2A2", **canvas._label_colors}
        for i in canvas._paint_order:
            if not canvas._compact and i not in canvas._chain_colors:
                continue
            element = canvas.molecule.atoms[i].element
            selected = i in selected_indices
            if i in canvas._trace_nodes and not selected:
                continue
            painter.setPen(QPen(QColor("#9F5970"), 1.5) if selected else Qt.PenStyle.NoPen)
            if i in canvas._chain_colors:
                painter.setBrush(canvas._chain_colors[i])
                radius = 2.3
            else:
                painter.setBrush(QColor(colors.get(element, "#394445")))
                radius = dot_radius * (.65 if element == "H" else 1.)
            radius += int(selected)
            painter.drawEllipse(positions[i], radius, radius)
    for i in label_indices:
        el = canvas.molecule.atoms[i].element
        box = boxes[i]
        if interactive:
            selected = i in selected_indices
            background = SKETCH_PAPER
            if hover == (i,):
                background = QColor("#D8F1EC")
                painter.setPen(QPen(QColor("#157D7B"), 1.7))
                painter.setBrush(background)
                painter.drawRoundedRect(box.adjusted(-3, -3, 3, 3), 8, 8)
            painter.setPen(QPen(QColor("#9F5970"), 1.5) if selected else Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#F6E7EC") if selected else background)
            painter.drawRoundedRect(box, 6, 6)
        painter.setPen(QColor(canvas._label_colors.get(el, "#394445")))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, el)
