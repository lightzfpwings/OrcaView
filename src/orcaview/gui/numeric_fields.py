"""Numeric editors with distinct step buttons, range hints and value cursors."""

from pathlib import Path

from PySide6.QtCore import QDir, QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractSpinBox, QDoubleSpinBox, QSpinBox, QToolTip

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
    QAbstractSpinBox::up-arrow { image: url(orcaviewControls:step-up.svg); width: 12px; height: 8px; }
    QAbstractSpinBox::down-arrow { image: url(orcaviewControls:step-down.svg); width: 12px; height: 8px; }
    QAbstractSpinBox::up-arrow:off, QAbstractSpinBox::up-arrow:disabled {
        image: url(orcaviewControls:step-up-muted.svg);
    }
    QAbstractSpinBox::down-arrow:off, QAbstractSpinBox::down-arrow:disabled {
        image: url(orcaviewControls:step-down-muted.svg);
    }
"""


def register_control_icons():
    # A Qt search path also supports Unicode install paths in QSS URLs.
    QDir.setSearchPaths("orcaviewControls", [str(Path(__file__).with_name("assets"))])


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
        register_control_icons()
        self.setStyleSheet(_STEPPER_STYLE)
        limit_numeric_cursor(self.lineEdit())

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
