"""Inspect printed optimization-cycle energies without changing the molecular geometry."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView,
    QLabel, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from orcaview.application.result_frames import result_frame_selection
from orcaview.core.models import Molecule
from orcaview.gui.energy_plot import EnergyPlot, energy_axis
from orcaview.gui.result_display import report_text
from orcaview.gui.result_table import enable_table_copy
from orcaview.gui.trajectory_dialog import FramePreview
from orcaview.i18n import tr
from orcaview.orca.geometry_convergence import CRITERIA


class _EnergyPlot(EnergyPlot):
    def __init__(self):
        super().__init__(tr("Optimization energy curve"))
        self.relative = False

    def _draw_points(self, painter):
        energies = [p.energy for p in self.points]
        if self.relative:
            energies = [(v - energies[0]) * 1000 for v in energies]
        low, high, ticks, labels = energy_axis(energies)
        fm = painter.fontMetrics()
        left = max(fm.horizontalAdvance(label) for label in labels) + 17
        area = QRectF(left, 33, self.width() - left - 36, self.height() - 86)
        center = Qt.AlignmentFlag.AlignCenter
        ink = QColor("#3b3438")
        axis = QColor("#9d969a")
        trace = QColor("#754258")
        painter.setPen(ink)
        caption = tr("Energy relative to first point (mEh)") if self.relative else tr("Energy (Eh)")
        painter.drawText(QRectF(10, 2, self.width() - 20, 26),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, caption)
        for value, label in zip(ticks, labels):
            y = area.bottom() - (value - low) / (high - low) * area.height()
            painter.setPen(QColor("#e6e1e3"))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(ink)
            painter.drawText(QRectF(0, y - 13, left - 8, 26),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, label)
        painter.setPen(axis)
        painter.drawLine(area.topLeft(), area.bottomLeft())
        painter.drawLine(area.bottomLeft(), area.bottomRight())
        # Give the stationary-point evaluation a distinct position and label.
        # All other x coordinates are the actual cycle numbers in the file.
        last_step = next(p.step for p in reversed(self.points) if p.step is not None)
        steps = [p.step if p.step is not None else last_step + 1 for p in self.points]
        span = steps[-1] - steps[0]
        for step, value in zip(steps, energies):
            x = area.left() + ((step - steps[0]) / span if span else .5) * area.width()
            y = area.bottom() - (value - low) / (high - low) * area.height()
            self.locations.append(QPointF(x, y))

        next_label = area.left() - 50
        for i, (point, here) in enumerate(zip(self.points, self.locations)):
            final = point.step is None
            if i and (final or steps[i] - steps[i-1] <= 1):
                style = Qt.PenStyle.DashLine if final else Qt.PenStyle.SolidLine
                painter.setPen(QPen(trace, 1.8, style))
                painter.drawLine(self.locations[i-1], here)
            if i == len(steps) - 1 or (here.x() >= next_label and self.locations[-1].x() - here.x() > 42):
                label = tr("Final") if final else str(point.step)
                width = fm.horizontalAdvance(label) + 8
                painter.setPen(ink)
                painter.drawText(QRectF(here.x() - width / 2, area.bottom() + 3, width, 22), center, label)
                next_label = here.x() + max(width, 37)
        # Draw markers after the lines so that they remain visible at flat energies.
        for point, here in zip(self.points, self.locations):
            painter.setPen(QPen(trace, 1.4))
            painter.setBrush(Qt.GlobalColor.white)
            if point.step is None:
                painter.drawPolygon(QPolygonF([here + QPointF(dx, dy) for dx, dy in
                                                ((0, -5), (5, 0), (0, 5), (-5, 0))]))
            else:
                painter.drawEllipse(here, 3.5, 3.5)
        if 0 <= self.row < len(self.locations):
            painter.setPen(QPen(QColor("#236e83"), 1.6))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(self.locations[self.row], 7, 7)
        painter.setPen(ink)
        painter.drawText(QRectF(area.left(), area.bottom() + 25, area.width(), 25), center, tr("Optimization step"))


class OptimizationCurveDialog(QDialog):
    def __init__(self, runs, parent=None, *, frames=(), source=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Optimization energy curve"))
        self.resize(1100, 610)
        self.runs = runs
        self.frames = {frame.energy_line: frame for frame in frames}
        self.source = source
        layout = QVBoxLayout(self)
        options = QHBoxLayout()
        self.run_choice = QComboBox()
        self.run_choice.setAccessibleName(tr("Optimization run"))
        for i, run in enumerate(runs, 1):
            label = tr("Optimization run {value}", value=i)
            if run.job:
                label += " · " + report_text(run.job)
            self.run_choice.addItem(label)
        self.run_choice.setVisible(len(runs) > 1)
        options.addWidget(self.run_choice)
        options.addStretch(1)
        self.units = QComboBox()
        self.units.setAccessibleName(tr("Energy scale"))
        self.units.addItems([tr("Energy (Eh)"), tr("Energy relative to first point (mEh)")])
        options.addWidget(self.units)
        layout.addLayout(options)
        panes = QSplitter(Qt.Orientation.Horizontal)
        panes.setChildrenCollapsible(False)
        chart = QWidget()
        chart_layout = QVBoxLayout(chart)
        chart_layout.setContentsMargins(0, 0, 0, 0)
        panes.addWidget(chart)
        details = QWidget()
        detail_layout = QVBoxLayout(details)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        self.convergence_heading = QLabel()
        detail_layout.addWidget(self.convergence_heading)
        self.criteria_table = QTableWidget(len(CRITERIA), 5)
        self.criteria_table.setAccessibleName(tr("Geometry convergence"))
        self.criteria_table.setHorizontalHeaderLabels([tr("Criterion"), tr("Value"), tr("Threshold"),
                                                       tr("Converged"), tr("Log line")])
        self.criteria_table.verticalHeader().hide()
        self.criteria_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.criteria_table.setAlternatingRowColors(True)
        self.criteria_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.criteria_table.horizontalHeader().setStretchLastSection(True)
        enable_table_copy(self.criteria_table)
        detail_layout.addWidget(self.criteria_table)
        self.no_criteria = QLabel(tr("No convergence criteria were printed for this point."))
        self.no_criteria.setWordWrap(True)
        detail_layout.addWidget(self.no_criteria)
        self.preview = FramePreview()
        detail_layout.addWidget(self.preview, 1)
        detail_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        panes.addWidget(details)
        self.preview.setVisible(bool(frames))
        panes.setSizes([635, 445])
        layout.addWidget(panes, 1)
        self.plot = _EnergyPlot()
        chart_layout.addWidget(self.plot, 3)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels((tr("Optimization step"), tr("Energy (Eh)"),
                                              tr("ΔE from first (mEh)"), tr("Source line number")))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        enable_table_copy(self.table)
        chart_layout.addWidget(self.table, 2)
        self.warning = QLabel(tr("Wavefunction not fully converged"))
        chart_layout.addWidget(self.warning)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)
        self.plot.selected.connect(self.table.selectRow)
        self.plot.activated.connect(self._show_frame)
        self.table.cellDoubleClicked.connect(lambda row, _column: self._show_frame(row))
        self.table.currentCellChanged.connect(self._select_point)
        self.units.currentIndexChanged.connect(self._set_scale)
        self.run_choice.setCurrentIndex(len(runs) - 1)
        self.run_choice.currentIndexChanged.connect(self._set_run)
        self._set_run(self.run_choice.currentIndex())

    def _set_scale(self, index):
        self.plot.relative = bool(index)
        self.plot.update()

    def _set_run(self, index):
        points = self.runs[index].points if index >= 0 else ()
        self.plot.points = points
        self.table.setRowCount(len(points))
        for i, point in enumerate(points):
            step = tr("Final") if point.step is None else str(point.step)
            if point.scf_warning:
                step += " *"
            relative = (point.energy - points[0].energy) * 1000
            for col, value in enumerate((step, f"{point.energy:.15g}", f"{relative:.10g}", str(point.line))):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, col, item)
        rows = range(len(points) - 1, -1, -1)
        selected = next((r for r in rows if points[r].criteria), None)
        if selected is None:
            selected = next((r for r in rows if points[r].line in self.frames), len(points) - 1)
        if selected >= 0 and points[selected].line in self.frames:
            self._show_frame(selected)
        else:
            self.table.selectRow(selected)
            self.preview.show_structure(None, tr("Double-click a point or energy to view its structure."))
        self._select_point(self.table.currentRow())

    def _select_point(self, row):
        self.plot.row = row
        self.preview.select_row(row)
        point = self.plot.points[row] if 0 <= row < len(self.plot.points) else None
        self.warning.setVisible(bool(point and point.scf_warning))
        step = tr("Optimization step {value}", value=point.step) if point and point.step is not None else tr("Final")
        self.convergence_heading.setText(tr("Geometry convergence") + " · " + step)
        values = {c.name: c for c in point.criteria} if point else {}
        self.criteria_table.setVisible(bool(values))
        self.no_criteria.setVisible(not values)
        for i, name in enumerate(CRITERIA):
            c = values.get(name)
            cells = [tr(name), f"{c.value:.15g}", f"{c.threshold:.15g}",
                     tr("Yes") if c.converged else tr("No"), str(c.line)] if c else [tr(name), "—", "—", "—", "—"]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.criteria_table.setItem(i, col, item)
        self.criteria_table.setFixedHeight(self.criteria_table.horizontalHeader().height()
                                           + self.criteria_table.verticalHeader().length()
                                           + 2 * self.criteria_table.frameWidth()
                                           + self.criteria_table.horizontalScrollBar().sizeHint().height())
        self.plot.update()

    def _show_frame(self, row):
        if not 0 <= row < len(self.plot.points):
            return
        self.table.selectRow(row)
        if self.preview.isHidden():
            self.preview.show()
            self.resize(max(self.width(), 1050), self.height())
        point = self.plot.points[row]
        frame = self.frames.get(point.line)
        if frame is None:
            self.preview.show_structure(None, tr("No usable coordinates were found for this point."))
        else:
            step = tr("Final") if point.step is None else tr("Optimization step {value}", value=point.step)
            energy = f"{point.energy:.15g}"
            if frame.geometry_line is not None:
                caption = tr("{step} · {energy} Eh · Coordinates at line {line}", step=step,
                             energy=energy, line=frame.geometry_line)
            else:
                source = frame.trajectory_source.path_hint or "XYZ"
                name = source.replace("\\", "/").rsplit("/", 1)[-1]
                caption = tr("{step} · {energy} Eh · {name}, frame {frame}", step=step,
                             energy=energy, name=name, frame=frame.trajectory_frame)
            molecule = Molecule(step, frame.atoms)
            job = self.runs[self.run_choice.currentIndex()].job
            selection = result_frame_selection(molecule, frame, self.source, point.line, job)
            self.preview.show_structure(molecule, caption, selection=selection, row=row)
