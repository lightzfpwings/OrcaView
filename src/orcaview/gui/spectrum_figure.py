"""Paint and export the spectrum figure shared by the preview, dialog and CLI."""

from __future__ import annotations

import math

from PySide6.QtCore import QIODevice, QPointF, QRectF, QSaveFile, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from orcaview.gui.spectrum_image_dialog import SpectrumImageDialog
from orcaview.gui.spectrum_preview_export import capture_spectrum_figure, save_spectrum_png
from orcaview.i18n import tr
from orcaview.results.nmr import ShieldingSpectrum
from orcaview.results.spectrum_profile import spectrum_csv


_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
_CENTER = Qt.AlignmentFlag.AlignCenter
_INK = QColor("#352e33")
_MUTED = QColor("#6d6467")
_AXIS = QColor("#a79da1")
_GRID = QColor("#e8e2e3")
_POSITIVE = "#904359"
_NEGATIVE = "#39736d"
PROFILE_SHAPES = (("Gaussian", "gaussian"), ("Lorentzian", "lorentzian"), ("Pseudo-Voigt", "pseudo-voigt"))


def _fmt(value, precision=5):
    return f"{value:.{precision}g}" if value else "0"


def _pen(color, width):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def axis_ticks(low, high, count):
    target = high / count - low / count
    if target <= 0 or not math.isfinite(target):
        return [low, high]
    magnitude = 10.0 ** math.floor(math.log10(target))
    if not magnitude:
        return [low, high]
    multiplier = min((1, 2, 2.5, 5, 10), key=lambda m: abs(m - target / magnitude))
    step = multiplier * magnitude
    if not math.isfinite(step):
        return [low, high]
    start = math.ceil(low / step)
    stop = math.floor(high / step)
    # Neighboring ticks can round to the same binary64 value on a nearly flat curve.
    candidates = (i * step for i in range(start, stop + 1))
    ticks = list(dict.fromkeys(tick for tick in candidates if low <= tick <= high))
    return ticks or [low, high]


def draw_traces(painter, rect, profile, style, *, compact=False, grid=None):
    """Draw the same sampled envelope and source sticks on every output device."""
    xmin, xmax = profile.limits
    scale = profile.scale(style)
    sticks = [(x, y) for x, y in profile.source.peaks if xmin <= x <= xmax]
    ymin = ymax = 0.0
    for samples in (sticks if style.layers != "curve" else (), profile.curve if style.layers != "sticks" else ()):
        for _, y in samples:
            ymin = min(y, ymin)
            ymax = max(y, ymax)
    if ymin == ymax:
        ymax = 1.0
    if not compact:
        extent = ymax - ymin
        if ymin < 0:
            ymin -= .06 * extent
        if ymax > 0:
            ymax += .06 * extent

    def px(x):
        t = (x - xmin) / (xmax - xmin)
        return rect.left() + (1 - t if style.reverse else t) * rect.width()

    def py(y):
        return rect.bottom() - (y - ymin) / (ymax - ymin) * rect.height()

    baseline = py(0)
    painter.save()
    painter.setClipRect(rect.adjusted(-2, -2, 2, 2), Qt.ClipOperation.IntersectClip)
    show_grid = style.grid if grid is None else grid
    if show_grid and not compact:
        painter.setPen(_pen(_GRID, .8))
        for value in axis_ticks(ymin / scale, ymax / scale, 4):
            y = py(value * scale)
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        for value in axis_ticks(xmin, xmax, 5 if rect.width() > 400 else 3):
            x = px(value)
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
    painter.setPen(_pen(_AXIS, 1))
    painter.drawLine(QPointF(rect.left(), baseline), QPointF(rect.right(), baseline))
    if style.layers != "curve":
        for x, y in sticks:
            color = _NEGATIVE if y < 0 else _POSITIVE
            painter.setPen(_pen(color, 1.55 if compact else 1.15))
            if y:
                painter.drawLine(QPointF(px(x), baseline), QPointF(px(x), py(y)))
            else:
                painter.setBrush(QColor(color))
                painter.drawEllipse(QPointF(px(x), baseline), 1.55, 1.55)
    if style.layers != "sticks" and profile.curve:
        path = QPainterPath()
        x0, y0 = profile.curve[0]
        path.moveTo(px(x0), py(y0))
        for x, y in profile.curve[1:]:
            path.lineTo(px(x), py(y))
        painter.setPen(_pen(style.color, style.stroke_width * (.65 if compact else 1.0)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
    painter.restore()
    return ymin / scale, ymax / scale


def _shape_label(shape):
    return tr(next(label for label, key in PROFILE_SHAPES if key == shape))


def plot_title(title, source):
    if isinstance(source, ShieldingSpectrum):
        job, separator, _ = title.rpartition(" · ")
        return job + separator + tr("Uncoupled {element} NMR", element=source.element)
    return title


class SpectrumFigure(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(280, 260)
        self.setObjectName("spectrumFigure")
        self.profile = self.style = None
        self.title = self.error = ""

    def capture(self, grid=None, size=None):
        return capture_spectrum_figure(self, grid, size)

    def export_image(self, parent):
        choose_spectrum_image(parent, plot_title(self.title, self.profile.source), self.capture, self.style.grid)

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            self.draw(painter, QRectF(self.rect()))
        finally:
            painter.end()

    def draw(self, painter, bounds, *, grid=None, background=True):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if background:
            painter.fillRect(bounds, Qt.GlobalColor.white)
        if self.error or not self.profile:
            painter.setPen(_MUTED)
            painter.drawText(bounds.adjusted(14, 0, -14, 0), _CENTER | Qt.TextFlag.TextWordWrap, self.error)
            return
        profile, style = self.profile, self.style
        left, right = bounds.left() + 70, bounds.right() - 30
        rect = QRectF(left, bounds.top() + 100, right - left, bounds.height() - 185)
        font = self.font()
        font.setPixelSize(17)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(_INK)
        title_box = bounds.adjusted(20, 8, -20, -bounds.height() + 54)
        painter.drawText(title_box, _CENTER | Qt.TextFlag.TextWordWrap, plot_title(self.title, profile.source))
        font.setPixelSize(12)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(_MUTED)
        if isinstance(profile.source, ShieldingSpectrum) and profile.source.reference is not None:
            reference = tr("Reference shielding σ = {value} ppm", value=f"{profile.source.reference:.10g}")
            painter.drawText(bounds.adjusted(12, 48, -12, -bounds.height() + 68), _CENTER, reference)
        y_label = tr("Relative height") if style.normalized else tr(profile.source.y_label)
        painter.drawText(QRectF(left, rect.top() - 25, rect.width(), 19), _LEFT, y_label)
        ymin, ymax = draw_traces(painter, rect, profile, style, grid=grid)
        painter.setPen(_pen(_AXIS, 1))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        painter.drawLine(rect.topLeft(), rect.bottomLeft())
        for value in axis_ticks(ymin, ymax, 4):
            fraction = (value - ymin) / (ymax - ymin)
            y = rect.bottom() - fraction * rect.height()
            painter.setPen(_MUTED)
            painter.drawText(QRectF(bounds.left(), y - 10, left - bounds.left() - 8, 20), _RIGHT,
                             _fmt(value, 4))
        xmin, xmax = profile.limits
        for value in axis_ticks(xmin, xmax, 5 if rect.width() > 400 else 3):
            fraction = (value - xmin) / (xmax - xmin)
            if style.reverse:
                fraction = 1 - fraction
            x = rect.left() + fraction * rect.width()
            painter.drawText(QRectF(x - 42, rect.bottom() + 5, 84, 20), _CENTER, _fmt(value, 5))
        axis_caption = f"{tr(profile.source.x_label)} ({profile.source.unit})"
        painter.setPen(_INK)
        painter.drawText(QRectF(left, rect.bottom() + 30, rect.width(), 20), _CENTER, axis_caption)
        y = bounds.bottom() - 15
        labels = []
        if style.layers != "curve":
            label = "Nuclear sites" if isinstance(profile.source, ShieldingSpectrum) else "Printed sticks"
            labels.append((tr(label), None))
        if style.layers != "sticks":
            text = f"{_shape_label(profile.shape)}  ·  {tr('FWHM')} {_fmt(profile.fwhm)} {profile.source.unit}"
            if profile.shape == "pseudo-voigt":
                text += f"  ·  {tr('Lorentzian fraction')} {_fmt(100 * profile.mix)}%"
            labels.append((text, style.color))
        metrics = painter.fontMetrics()
        total = sum(20 + metrics.horizontalAdvance(label) for label, _ in labels) + 16 * (len(labels) - 1)
        x = max(bounds.left() + 8, bounds.center().x() - total / 2)
        for label, color in labels:
            if color is None:
                positive = any(value >= 0 for _, value in profile.source.peaks)
                negative = any(value < 0 for _, value in profile.source.peaks)
                if positive:
                    painter.setPen(_pen(_POSITIVE, 1.5))
                    painter.drawLine(QPointF(x + 5, y + 3), QPointF(x + 5, y - 5))
                if negative:
                    painter.setPen(_pen(_NEGATIVE, 1.5))
                    painter.drawLine(QPointF(x + 10, y - 2), QPointF(x + 10, y + 5))
            else:
                painter.setPen(_pen(color, style.stroke_width))
                painter.drawLine(QPointF(x, y), QPointF(x + 13, y))
            width = metrics.horizontalAdvance(label)
            painter.setPen(_MUTED)
            painter.drawText(QRectF(x + 20, y - 9, width + 2, 18), _LEFT, label)
            x += width + 36


def choose_spectrum_image(parent, title, capture, grid):
    dialog = SpectrumImageDialog(title, capture, grid, parent)
    try:
        dialog.exec()
    finally:
        dialog.deleteLater()


def save_spectrum_figure(figure, filename, kind):
    """Write the desktop figure using a paint device without showing a window."""
    if figure.error:
        raise ValueError(figure.error)
    if kind == "png":
        save_spectrum_png(filename, figure)
        return
    profile, style = figure.profile, figure.style
    output = QSaveFile(str(filename))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(output.errorString())
    curve = None if kind == "sticks" else profile.curve
    data = spectrum_csv(profile.source, curve, scale=profile.scale(style),
                        normalized=style.normalized).encode("utf-8")
    success = output.write(data) == len(data)
    if not success or not output.commit():
        output.cancelWriting()
        raise OSError(output.errorString())
