"""Numeric editors with distinct step buttons, range hints and value cursors."""

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QAbstractSpinBox, QDoubleSpinBox, QSpinBox, QStyle, QStyleOptionSpinBox, QToolTip

from orcaview.i18n import tr


_STEPPER_STYLE = """
    QAbstractSpinBox {
        background: #FFFDF9; border: 1px solid #C9B9AF; border-radius: 4px; padding: 5px 6px;
    }
    QAbstractSpinBox:focus { border-color: #904359; }
    QAbstractSpinBox QLineEdit {
        background: transparent; border: none; padding: 0;
        selection-background-color: #904359; selection-color: white;
    }
    QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
        subcontrol-origin: padding; width: 24px; background: #F3EAE3;
        border: none; border-left: 1px solid #C9B9AF;
    }
    QAbstractSpinBox::up-button {
        subcontrol-position: top right; border-top-right-radius: 3px; border-bottom: 1px solid #C9B9AF;
    }
    QAbstractSpinBox::down-button { subcontrol-position: bottom right; border-bottom-right-radius: 3px; }
    QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover { background: #F2E4E6; }
    QAbstractSpinBox::up-button:pressed, QAbstractSpinBox::down-button:pressed { background: #E5CDD2; }
    QAbstractSpinBox::up-button:off, QAbstractSpinBox::down-button:off,
    QAbstractSpinBox::up-button:disabled, QAbstractSpinBox::down-button:disabled { background: #FAF6F1; }
"""


class _ValueCursor(QObject):
    @staticmethod
    def _over_value(editor, point):
        caret = editor.cursorRect()
        if not caret.top() <= point.y() < caret.top() + caret.height():
            return False
        text = editor.displayText()
        spin = editor.parentWidget()
        start, end = 0, len(text)
        if isinstance(spin, QAbstractSpinBox):
            if spin.specialValueText() and text == spin.specialValueText():
                return False
            start, end = len(spin.prefix()), end - len(spin.suffix())
        # The visible caret already accounts for alignment, padding and horizontal scrolling.
        width = editor.fontMetrics().horizontalAdvance
        origin = caret.center().x() - width(text[:editor.cursorPosition()])
        return origin + width(text[:start]) <= point.x() < origin + width(text[:end])

    def eventFilter(self, editor, event):
        kind = event.type()
        if kind not in (QEvent.Type.Enter, QEvent.Type.MouseMove, QEvent.Type.Leave):
            return False
        shape = Qt.CursorShape.ArrowCursor
        if kind != QEvent.Type.Leave and not editor.isReadOnly() and self._over_value(editor, event.position()):
            shape = Qt.CursorShape.IBeamCursor
        if editor.cursor().shape() != shape:
            editor.setCursor(shape)
        return False


def limit_numeric_cursor(editor):
    editor.setMouseTracking(True)
    editor.setCursor(Qt.CursorShape.ArrowCursor)
    editor.installEventFilter(_ValueCursor(editor))


class _NumericField:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setStyleSheet(_STEPPER_STYLE)
        limit_numeric_cursor(self.lineEdit())

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.buttonSymbols() == QAbstractSpinBox.ButtonSymbols.NoButtons:
            return
        option = QStyleOptionSpinBox()
        self.initStyleOption(option)
        # Some native styles keep both arrows enabled in the style option at the bounds.
        steps = self.stepEnabled()
        # Use the same state and hit rectangles as Qt's increment and decrement actions.
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            for control, step, direction in (
                (QStyle.SubControl.SC_SpinBoxUp, QAbstractSpinBox.StepEnabledFlag.StepUpEnabled, -1),
                (QStyle.SubControl.SC_SpinBoxDown, QAbstractSpinBox.StepEnabledFlag.StepDownEnabled, 1),
            ):
                rect = self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, option, control, self)
                center = QRectF(rect).center()
                color = QColor("#514441" if self.isEnabled() and steps & step else "#AD9C92")
                painter.setPen(QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPolyline(QPolygonF((center + QPointF(-5, -2.5 * direction),
                                                center + QPointF(0, 2.5 * direction),
                                                center + QPointF(5, -2.5 * direction))))

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            bounds = tr("Allowed range {low} to {high}", low=self.textFromValue(self.minimum()),
                        high=self.textFromValue(self.maximum()))
            QToolTip.showText(event.globalPos(), "\n".join(filter(None, (self.toolTip(), bounds))), self)
            return True
        return super().event(event)


class IntegerField(_NumericField, QSpinBox):
    pass


class DecimalField(_NumericField, QDoubleSpinBox):
    pass
