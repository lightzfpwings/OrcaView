"""Inspect the printed IRC energy profile and its corresponding geometries."""

import math
from pathlib import PurePath

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHeaderView,
    QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from orcaview.core.models import Molecule
from orcaview.gui.result_display import report_text
from orcaview.gui.result_table import enable_table_copy
from orcaview.gui.spectrum_figure import axis_ticks
from orcaview.gui.trajectory_dialog import FramePreview, result_frame_selection
from orcaview.i18n import tr


def _signed_step(value):
    return f"{value:+.9g}" if value else "0"


def _step_ticks(start, end, count):
    interval = max(1, math.ceil((end - start) / count))
    first = math.ceil(start / interval) * interval
    return range(first, math.floor(end) + 1, interval)


class _IrcPlot(QWidget):
    selected = Signal(int)
    activated = Signal(int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(325, 210)
        self.setAccessibleName(tr("IRC energy profile"))
        self.points = ()
        self.positive_direction = ""
        self.row = -1
        self.locations = []

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            self._draw(painter)
        finally:
            painter.end()

    def _draw(self, painter):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), Qt.GlobalColor.white)
        self.locations = []
        if not self.points:
            return

        energies = [point.energy for point in self.points]
        low, high = min(energies), max(energies)
        pad = (high - low) * .1 if high > low else max(abs(high) * 1.e-9, 1.e-6)
        low, high = low - pad, high + pad
        energy_ticks = axis_ticks(low, high, 5)
        spacing = energy_ticks[1] - energy_ticks[0] if len(energy_ticks) > 1 else high - low
        decimals = min(14, max(0, 1 - math.floor(math.log10(spacing))))
        labels = [f"{value:.{decimals}f}" for value in energy_ticks]
        fm = painter.fontMetrics()
        left = max(fm.horizontalAdvance(label) for label in labels) + 17
        area = QRectF(left, 33, max(1, self.width() - left - 34), self.height() - 104)
        align_middle = Qt.AlignmentFlag.AlignVCenter
        center = Qt.AlignmentFlag.AlignCenter
        ink = QColor("#3b3438")
        trace = QColor("#754258")
        painter.setPen(ink)
        painter.drawText(QRectF(10, 2, self.width() - 20, 26), align_middle, tr("Energy (Eh)"))

        def plot_y(energy):
            return area.bottom() - (energy - low) / (high - low) * area.height()

        for value, label in zip(energy_ticks, labels):
            y = plot_y(value)
            painter.setPen(QColor("#e6e1e3"))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(ink)
            painter.drawText(QRectF(0, y - 13, left - 8, 26),
                             Qt.AlignmentFlag.AlignRight | align_middle, label)
        painter.setPen(QColor("#9d969a"))
        painter.drawLine(area.topLeft(), area.bottomLeft())
        painter.drawLine(area.bottomLeft(), area.bottomRight())

        steps = [point.coordinate for point in self.points]
        start, end = min(0, steps[0]), max(0, steps[-1])
        span = end - start

        def plot_x(step):
            return area.left() + ((step - start) / span if span else .5) * area.width()

        self.locations = [QPointF(plot_x(step), plot_y(energy)) for step, energy in zip(steps, energies)]
        count = max(1, min(6, int(area.width() / 65)))
        step_ticks = _step_ticks(start, end, count)
        if 0 in steps:
            zero = plot_x(0)
            painter.setPen(QPen(QColor("#9d969a"), 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(zero, area.top()), QPointF(zero, area.bottom()))

        painter.setPen(QPen(trace, 1.8))
        for index in range(1, len(steps)):
            if steps[index] - steps[index - 1] <= 1:
                painter.drawLine(self.locations[index - 1], self.locations[index])

        for point, here in zip(self.points, self.locations):
            painter.setPen(QPen(trace, 1.4))
            painter.setBrush(Qt.GlobalColor.white)
            if point.is_transition_state:
                painter.drawPolygon(QPolygonF([here + QPointF(dx, dy) for dx, dy in
                                                ((0, -5), (5, 0), (0, 5), (-5, 0))]))
            else:
                painter.drawEllipse(here, 3.5, 3.5)
        if 0 <= self.row < len(self.locations):
            painter.setPen(QPen(QColor("#236e83"), 1.6))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(self.locations[self.row], 7, 7)

        has_ts = any(point.is_transition_state for point in self.points)
        painter.setPen(ink)
        for value in step_ticks:
            label = "0 · TS" if value == 0 and has_ts else _signed_step(value)
            width = fm.horizontalAdvance(label) + 8
            painter.drawText(QRectF(plot_x(value) - width / 2, area.bottom() + 3, width, 22), center, label)
        directions = QRectF(area.left(), area.bottom() + 24, area.width(), 20)
        if steps[0] < 0:
            painter.drawText(directions, Qt.AlignmentFlag.AlignLeft | align_middle, tr("Backward IRC"))
        if steps[-1] > 0:
            painter.drawText(directions, Qt.AlignmentFlag.AlignRight | align_middle, self.positive_direction)
        painter.drawText(directions.translated(0, 20), center, tr("IRC step"))

    def _point_at(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self.locations:
            return None
        distances = [(pos - event.position()).manhattanLength() for pos in self.locations]
        closest = distances.index(min(distances))
        return closest if distances[closest] < 15 else None

    def mousePressEvent(self, event):
        if (row := self._point_at(event)) is not None:
            self.selected.emit(row)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if (row := self._point_at(event)) is not None:
            self.activated.emit(row)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class IrcDialog(QDialog):
    def __init__(self, paths, parent=None, *, source=None):
        super().__init__(parent)
        self.setWindowTitle(tr("IRC energy profile"))
        self.resize(1050, 550)
        self.paths = paths
        self.source = source
        layout = QVBoxLayout(self)
        self.path_choice = QComboBox()
        self.path_choice.setAccessibleName(tr("IRC path"))
        for index, path in enumerate(paths, 1):
            label = tr("IRC path {value}", value=index)
            if path.job:
                label += " · " + report_text(path.job)
            self.path_choice.addItem(label)
        self.path_choice.setVisible(len(paths) > 1)
        layout.addWidget(self.path_choice)

        panes = QSplitter(Qt.Orientation.Horizontal)
        panes.setChildrenCollapsible(False)
        chart = QWidget()
        chart_layout = QVBoxLayout(chart)
        chart_layout.setContentsMargins(0, 0, 0, 0)
        panes.addWidget(chart)
        self.preview = FramePreview()
        panes.addWidget(self.preview)
        panes.setSizes([665, 355])
        layout.addWidget(panes, 1)
        self.plot = _IrcPlot()
        chart_layout.addWidget(self.plot, 3)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels((tr("IRC step"), tr("Direction"), tr("Energy (Eh)"),
                                              tr("Source line number")))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        enable_table_copy(self.table)
        chart_layout.addWidget(self.table, 2)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)

        self.plot.selected.connect(self.table.selectRow)
        self.plot.activated.connect(self._show_frame)
        self.table.cellDoubleClicked.connect(lambda row, _column: self._show_frame(row))
        self.table.currentCellChanged.connect(self._select_point)
        self.path_choice.currentIndexChanged.connect(self._set_path)
        self._set_path(self.path_choice.currentIndex())

    def _set_path(self, index):
        points = self.paths[index].points if index >= 0 else ()
        self.plot.points = points
        downhill = points and points[0].coordinate == 0 and not points[0].is_transition_state
        self.plot.positive_direction = tr("Downhill IRC") if downhill else tr("Forward IRC")
        self.table.setRowCount(len(points))
        for row, point in enumerate(points):
            if point.is_transition_state:
                direction = tr("Transition state (TS)")
            elif point.coordinate < 0:
                direction = tr("Backward IRC")
            elif point.coordinate > 0:
                direction = self.plot.positive_direction
            else:
                direction = tr("IRC start")
            values = (_signed_step(point.coordinate), direction, f"{point.energy:.15g}", str(point.line))
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)
        if points:
            self.table.selectRow(min(range(len(points)), key=lambda row: abs(points[row].coordinate)))
        self._select_point(self.table.currentRow())
        self.preview.show_structure(None, tr("Double-click a point or energy to view its structure."))

    def _select_point(self, row):
        self.plot.row = row
        self.preview.select_row(row)
        self.plot.update()

    def _show_frame(self, row):
        if not 0 <= row < len(self.plot.points):
            return
        self.table.selectRow(row)
        point = self.plot.points[row]
        if not point.atoms:
            self.preview.show_structure(None, tr("No usable coordinates were found for this point."))
            return
        if point.is_transition_state:
            step = tr("Transition state (TS)")
        elif point.coordinate == 0:
            step = tr("IRC start")
        else:
            step = tr("IRC step {value}", value=_signed_step(point.coordinate))
        energy = f"{point.energy:.15g}"
        if point.geometry_line is not None:
            caption = tr("{step} · {energy} Eh · Coordinates at line {line}", step=step,
                         energy=energy, line=point.geometry_line)
        else:
            source = point.trajectory_source
            name = PurePath((source.path_hint or "").replace("\\", "/")).name or "XYZ"
            caption = tr("{step} · {energy} Eh · {name}, frame {frame}", step=step, energy=energy,
                         name=name, frame=point.trajectory_frame)
        molecule = Molecule(step, point.atoms)
        job = self.paths[self.path_choice.currentIndex()].job
        selection = result_frame_selection(molecule, point, self.source, point.line, job)
        self.preview.show_structure(molecule, caption, selection=selection, row=row)
