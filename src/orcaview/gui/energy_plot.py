"""Shared painting and point selection for optimization, IRC and NEB energy curves."""

from math import floor, log10

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from orcaview.gui.spectrum_figure import axis_ticks


def energy_axis(energies):
    low, high = min(energies), max(energies)
    pad = (high - low) * .1 if high > low else max(abs(high) * 1e-9, 1e-6)
    low, high = low - pad, high + pad
    ticks = axis_ticks(low, high, 5)
    spacing = ticks[1] - ticks[0] if len(ticks) > 1 else high - low
    decimals = min(14, max(0, 1 - floor(log10(spacing))))
    return low, high, ticks, [f"{value:.{decimals}f}" for value in ticks]


class EnergyPlot(QWidget):
    selected = Signal(int)
    activated = Signal(int)

    def __init__(self, title):
        super().__init__()
        self.setAccessibleName(title)
        self.setMinimumSize(325, 210)
        self.points = ()
        self.row = -1
        self.locations = []

    def paintEvent(self, event):
        with QPainter(self) as painter:
            self._draw(painter)

    def _draw(self, painter):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), Qt.GlobalColor.white)
        self.locations = []
        if self.points:
            self._draw_points(painter)

    def _point_at(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return None
        closest, distance = None, 15
        position = event.position()
        for row, point in enumerate(self.locations):
            delta = (point - position).manhattanLength()
            if delta < distance:
                closest, distance = row, delta
        return closest

    def mousePressEvent(self, event):
        if (row := self._point_at(event)) is None:
            super().mousePressEvent(event)
        else:
            self.selected.emit(row)
            event.accept()

    def mouseDoubleClickEvent(self, event):
        if (row := self._point_at(event)) is None:
            super().mouseDoubleClickEvent(event)
        else:
            self.activated.emit(row)
            event.accept()
