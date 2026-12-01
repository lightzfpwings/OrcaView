"""Numeric editors with a text cursor confined to the displayed value."""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractSpinBox, QDoubleSpinBox, QSpinBox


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


class IntegerField(QSpinBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        limit_numeric_cursor(self.lineEdit())


class DecimalField(QDoubleSpinBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        limit_numeric_cursor(self.lineEdit())
