"""Shared camera controls for molecular structures and vibrational motion."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from orcaview.gui.numeric_fields import DecimalField
from orcaview.gui.view_icons import rotation_icon
from orcaview.gui.view_orientation import AXIS_COLORS
from orcaview.i18n import tr


DEFAULT_ROTATION_STEP = 15.
_CONTROL_SIZE = 36
_BUTTON_STYLE = """
    QPushButton { background: #FFFDF9; border: 1px solid #DDD5CB; border-radius: 5px; padding: 0; }
    QPushButton:hover { background: #F2E4E6; border-color: #AB7884; }
    QPushButton:focus { border-color: #904359; }
    QPushButton:pressed { background: #E5CDD2; }
    QPushButton:disabled { color: #857976; background: #EFEAE4; border-color: #DDD5CB; }
"""


def _control_row(widget, spacing=4):
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    return layout


def _view_button(text="", *, square=False):
    button = QPushButton(text)
    button.setAutoDefault(False)
    button.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)
    button.setFixedHeight(_CONTROL_SIZE)
    if square:
        button.setFixedWidth(_CONTROL_SIZE)
    return button


def reset_view_button(current_view):
    button = _view_button(tr("Reset view"))
    button.setStyleSheet(_BUTTON_STYLE + "QPushButton { padding: 0 13px; }")
    button.clicked.connect(lambda: current_view().fit())
    return button


def axis_view_controls(current_view):
    controls = QWidget()
    controls.setObjectName("axisViewControls")
    controls.setStyleSheet(_BUTTON_STYLE + "QPushButton { font-weight: 600; }")
    layout = _control_row(controls)
    for axis, color in zip("xyz", AXIS_COLORS):
        label = axis.upper()
        button = _view_button(label, square=True)
        button.setObjectName(f"viewAlong{label}")
        button.setStyleSheet(f"QPushButton:enabled {{ color: {color}; }}")
        hint = tr("View from the +{axis} axis", axis=label)
        button.setAccessibleName(hint)
        button.setToolTip(hint)
        button.clicked.connect(lambda checked=False, axis=axis: current_view().view_along(axis))
        layout.addWidget(button)
    return controls


class ViewControls(QWidget):
    def __init__(self, current_view):
        super().__init__()
        layout = _control_row(self, spacing=8)
        reset = reset_view_button(current_view)
        reset.setObjectName("resetView")
        layout.addWidget(reset)
        for group in (axis_view_controls(current_view), self._rotation_controls(current_view),
                      self._rotation_step_controls()):
            divider = QFrame()
            divider.setObjectName("viewControlSeparator")
            divider.setFixedSize(1, 22)
            divider.setStyleSheet("background: #DDD5CB; border: none;")
            layout.addWidget(divider, alignment=Qt.AlignmentFlag.AlignVCenter)
            layout.addWidget(group)
        layout.addStretch()

    def _rotation_controls(self, current_view):
        controls = QWidget()
        controls.setObjectName("rotationControls")
        controls.setStyleSheet(_BUTTON_STYLE)
        layout = _control_row(controls)
        for name, label, hint, axis, sign in (
            ("rotateLeft", tr("Left"), tr("Turn left about the view’s y-axis"), "y", -1),
            ("rotateRight", tr("Right"), tr("Turn right about the view’s y-axis"), "y", 1),
            ("rotateForward", tr("Forward"), tr("Tilt the top edge toward you about the view’s x-axis"), "x", 1),
            ("rotateBackward", tr("Back"), tr("Tilt the top edge away from you about the view’s x-axis"), "x", -1),
            ("rotateUp", tr("Up ↺"), tr("Rotate counterclockwise about the view’s z-axis to raise the right edge"), "z", 1),
            ("rotateDown", tr("Down ↻"), tr("Rotate clockwise about the view’s z-axis to lower the right edge"), "z", -1),
        ):
            if name in ("rotateForward", "rotateUp"):
                layout.addSpacing(4)
            button = _view_button(square=True)
            button.setObjectName(name)
            button.setIcon(rotation_icon(axis, sign))
            button.setIconSize(QSize(20, 20))
            button.setAccessibleName(label)
            button.setToolTip(hint)
            button.clicked.connect(
                lambda checked=False, axis=axis, sign=sign:
                current_view().rotate_view(axis, sign * self.rotation_angle.value())
            )
            layout.addWidget(button)
        return controls

    def _rotation_step_controls(self):
        controls = QWidget()
        controls.setObjectName("rotationStepControls")
        layout = _control_row(controls, spacing=6)
        angle = self.rotation_angle = DecimalField()
        angle.setObjectName("rotationAngle")
        angle.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)
        angle.setFixedHeight(_CONTROL_SIZE)
        angle.setRange(0, 360)
        angle.setDecimals(2)
        angle.setValue(DEFAULT_ROTATION_STEP)
        angle.setSuffix("°")
        angle.setMinimumWidth(100)
        angle.setAccessibleName(tr("Rotation angle"))
        angle.setToolTip(tr("Angle per click of a rotation button"))
        layout.addWidget(angle)
        low, high = angle.minimum(), angle.maximum()
        bounds = QLabel(f"{low:g}–{high:g}{angle.suffix()}")
        bounds.setObjectName("rotationAngleRange")
        bounds.setStyleSheet("color: #70635F; font-size: 12px;")
        layout.addWidget(bounds, alignment=Qt.AlignmentFlag.AlignVCenter)
        return controls
