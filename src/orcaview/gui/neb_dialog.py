"""Browse an ORCA NEB band and a separately refined transition state."""

from math import ceil, floor, log10
from pathlib import PurePath

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView,
    QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from orcaview.core.models import Molecule
from orcaview.gui.result_display import report_text
from orcaview.gui.result_table import enable_table_copy
from orcaview.gui.spectrum_figure import axis_ticks
from orcaview.gui.trajectory_dialog import FramePreview, result_frame_selection
from orcaview.i18n import tr


def _source_name(source, fallback):
    if source is not None and source.path_hint:
        return PurePath(source.path_hint.replace("\\", "/")).name or fallback
    return fallback


class _BandPlot(QWidget):
    selected = Signal(int)
    activated = Signal(int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(325, 210)
        self.setAccessibleName(tr("NEB energy profile"))
        self.points = ()
        self.locations = []
        self.relative = True
        self.row = -1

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

        energies = [point.relative_energy if self.relative else point.energy for point in self.points]
        low, high = min(energies), max(energies)
        pad = (high - low) * .1 if high > low else max(abs(high) * 1.e-9, 1.e-6)
        low, high = low - pad, high + pad
        ticks = axis_ticks(low, high, 5)
        spacing = ticks[1] - ticks[0] if len(ticks) > 1 else high - low
        decimals = min(14, max(0, 1 - floor(log10(spacing))))
        labels = [f"{value:.{decimals}f}" for value in ticks]
        fm = painter.fontMetrics()
        left = max(fm.horizontalAdvance(label) for label in labels) + 17
        area = QRectF(left, 33, max(1, self.width() - left - 35), self.height() - 86)
        middle = Qt.AlignmentFlag.AlignVCenter
        center = Qt.AlignmentFlag.AlignCenter
        ink, trace, axis = QColor("#3b3438"), QColor("#754258"), QColor("#9d969a")
        painter.setPen(ink)
        heading = tr("Relative energy (kcal/mol)") if self.relative else tr("Energy (Eh)")
        painter.drawText(QRectF(10, 2, self.width() - 20, 26), Qt.AlignmentFlag.AlignLeft | middle, heading)

        def y(energy):
            return area.bottom() - (energy - low) / (high - low) * area.height()

        for value, label in zip(ticks, labels):
            painter.setPen(QColor("#e6e1e3"))
            painter.drawLine(QPointF(area.left(), y(value)), QPointF(area.right(), y(value)))
            painter.setPen(ink)
            painter.drawText(QRectF(0, y(value) - 13, left - 8, 26), Qt.AlignmentFlag.AlignRight | middle, label)
        painter.setPen(axis)
        painter.drawLine(area.topLeft(), area.bottomLeft())
        painter.drawLine(area.bottomLeft(), area.bottomRight())

        images = [(row, point.image) for row, point in enumerate(self.points) if point.image is not None]
        numbers = dict(images)
        start, end = (images[0][1], images[-1][1]) if images else (0, 0)
        span = end - start

        def x(image):
            return area.left() + ((image - start) / span if span else .5) * area.width()

        # The refined TS has no image number. A small graphical offset from
        # the CI keeps the two independently selectable even at equal energies.
        ci = next((point.image for point in self.points if point.is_climbing_image), (start + end) / 2)
        offset = min(18, area.width() / max(1, span) / 2)
        ts_x = min(area.right(), x(ci) + offset) if ci < end else max(area.left(), x(ci) - offset)
        self.locations = [QPointF(x(numbers[row]) if row in numbers else ts_x, y(energy))
                          for row, energy in enumerate(energies)]
        painter.setPen(QPen(trace, 1.8))
        for (last_row, last_image), (row, image) in zip(images, images[1:]):
            if image == last_image + 1:
                painter.drawLine(self.locations[last_row], self.locations[row])

        stride = max(1, ceil(span / max(1, min(6, int(area.width() / 45)))))
        painter.setPen(ink)
        if images:
            for image in range(start, end + 1, stride):
                width = fm.horizontalAdvance(str(image)) + 8
                painter.drawText(QRectF(x(image) - width / 2, area.bottom() + 3, width, 22), center, str(image))
        painter.drawText(QRectF(area.left(), area.bottom() + 25, area.width(), 25), center, tr("NEB image"))

        for point, here in zip(self.points, self.locations):
            painter.setPen(QPen(trace, 1.4))
            painter.setBrush(Qt.GlobalColor.white)
            if point.image is None:
                painter.drawPolygon(QPolygonF([here + QPointF(dx, dy) for dx, dy in
                                                ((0, -5), (5, 0), (0, 5), (-5, 0))]))
                painter.drawText(here + QPointF(8, -7), "TS")
            elif point.is_climbing_image:
                painter.drawRect(QRectF(here.x() - 4, here.y() - 4, 8, 8))
                painter.drawText(here + QPointF(-fm.horizontalAdvance("CI") - 8, -7), "CI")
            else:
                painter.drawEllipse(here, 3.5, 3.5)
        if 0 <= self.row < len(self.locations):
            painter.setPen(QPen(QColor("#236e83"), 1.6))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(self.locations[self.row], 7, 7)

    def _point_at(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.locations:
            distances = [(point - event.position()).manhattanLength() for point in self.locations]
            closest = distances.index(min(distances))
            if distances[closest] < 15:
                return closest
        return None

    def mousePressEvent(self, event):
        if (row := self._point_at(event)) is not None:
            self.selected.emit(row)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if (row := self._point_at(event)) is not None:
            self.activated.emit(row)
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)


class NebDialog(QDialog):
    def __init__(self, paths, parent=None, *, source_name="", source=None):
        super().__init__(parent)
        self.setWindowTitle(tr("NEB energy profile"))
        self.resize(1050, 550)
        self.paths = paths
        self.source_name = source_name
        self.source = source
        layout = QVBoxLayout(self)
        options = QHBoxLayout()
        self.path_choice = QComboBox()
        self.path_choice.setAccessibleName(tr("NEB path"))
        for index, path in enumerate(paths, 1):
            label = (tr("NEB iteration {value}", value=path.iteration) if path.iteration is not None
                     else tr("NEB path {value}", value=index))
            if path.job:
                label += " · " + report_text(path.job)
            if path.iteration is None:
                label += " · " + path.kind
            self.path_choice.addItem(label)
        self.path_choice.setVisible(len(paths) > 1)
        final = next((index for index in range(len(paths) - 1, -1, -1)
                      if paths[index].complete and paths[index].iteration is None), len(paths) - 1)
        self.path_choice.setCurrentIndex(final)
        options.addWidget(self.path_choice)
        options.addStretch(1)
        self.units = QComboBox()
        self.units.setAccessibleName(tr("Energy scale"))
        self.units.addItems([tr("Relative energy (kcal/mol)"), tr("Energy (Eh)")])
        options.addWidget(self.units)
        layout.addLayout(options)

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
        self.plot = _BandPlot()
        chart_layout.addWidget(self.plot, 3)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels((tr("NEB image"), tr("Energy (Eh)"),
                                              tr("Relative energy (kcal/mol)"), tr("Source line number")))
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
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
        self.units.currentIndexChanged.connect(self._set_scale)
        self._set_path(self.path_choice.currentIndex())

    def _set_scale(self, index):
        self.plot.relative = index == 0
        self.plot.update()

    def _set_path(self, index):
        if index < 0:
            return
        path = self.paths[index]
        self.plot.points = path.points
        source_name = _source_name(path.iteration_source, self.source_name)
        self.table.horizontalHeaderItem(3).setToolTip(source_name)
        self.table.setRowCount(len(path.points))
        for row, point in enumerate(path.points):
            label = str(point.image) if point.image is not None else tr("Refined transition state")
            if point.is_climbing_image:
                label += " · CI"
            values = (label, f"{point.energy:.15g}", f"{point.relative_energy:.8g}", str(point.line))
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 0 and point.is_climbing_image:
                    item.setToolTip(tr("Climbing image"))
                elif column == 3:
                    item.setToolTip(source_name)
                self.table.setItem(row, column, item)
        self.table.selectRow(next((row for row, point in enumerate(path.points) if point.is_climbing_image), 0))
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
        if point.image is None:
            label = tr("Refined transition state")
        else:
            label = tr("NEB image {value}", value=point.image)
            if point.is_climbing_image:
                label += " · " + tr("Climbing image")
        energy = f"{point.energy:.15g}"
        if point.geometry_line is not None:
            caption = tr("{step} · {energy} Eh · Coordinates at line {line}", step=label,
                         energy=energy, line=point.geometry_line)
        else:
            caption = tr("{step} · {energy} Eh · {name}, frame {frame}", step=label, energy=energy,
                         name=_source_name(point.trajectory_source, "XYZ"), frame=point.trajectory_frame)
        molecule = Molecule(label, point.atoms)
        path = self.paths[self.path_choice.currentIndex()]
        selection = result_frame_selection(molecule, point, self.source, point.line, path.job,
                                           energy_source=path.iteration_source)
        self.preview.show_structure(molecule, caption, selection=selection, row=row)
