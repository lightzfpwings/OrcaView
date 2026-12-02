"""Shared camera controls for molecular structures and vibrational motion."""

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from orcaview.gui.numeric_fields import DecimalField
from orcaview.gui.view_icons import rotation_icon
from orcaview.gui.view_orientation import AXIS_COLORS
from orcaview.i18n import tr


DEFAULT_ROTATION_STEP = 15.


def axis_view_controls(current_view):
    controls = QWidget()
    controls.setObjectName("axisViewControls")
    controls.setStyleSheet("""
        QPushButton { min-width: 18px; padding: 7px 5px; font-weight: 600; }
        QPushButton:focus { border-color: #904359; }
        QPushButton:pressed { background: #E5CDD2; }
    """)
    layout = QHBoxLayout(controls)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(2)
    for axis, color in zip("xyz", AXIS_COLORS):
        label = axis.upper()
        button = QPushButton(label)
        button.setObjectName(f"viewAlong{label}")
        button.setAutoDefault(False)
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
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        reset = QPushButton(tr("Reset view"))
        reset.setObjectName("resetView")
        reset.setAutoDefault(False)
        reset.clicked.connect(lambda: current_view().fit())
        layout.addWidget(reset)
        layout.addWidget(axis_view_controls(current_view))
        layout.addWidget(self._rotation_controls(current_view))

    def _rotation_controls(self, current_view):
        controls = QWidget()
        controls.setObjectName("rotationControls")
        layout = QHBoxLayout(controls)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self.rotation_angle = DecimalField()
        self.rotation_angle.setObjectName("rotationAngle")
        self.rotation_angle.setRange(0, 360)
        self.rotation_angle.setDecimals(2)
        self.rotation_angle.setValue(DEFAULT_ROTATION_STEP)
        self.rotation_angle.setSuffix("°")
        self.rotation_angle.setMinimumWidth(100)
        self.rotation_angle.setAccessibleName(tr("Rotation angle"))
        self.rotation_angle.setToolTip(tr("Angle per click of a rotation button"))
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
            button = QPushButton()
            button.setObjectName(name)
            button.setAutoDefault(False)
            button.setIcon(rotation_icon(axis, sign))
            button.setIconSize(QSize(20, 20))
            button.setAccessibleName(label)
            button.setToolTip(hint)
            button.clicked.connect(
                lambda checked=False, axis=axis, sign=sign:
                current_view().rotate_view(axis, sign * self.rotation_angle.value())
            )
            layout.addWidget(button)
        layout.addSpacing(5)
        layout.addWidget(self.rotation_angle)
        low, high = self.rotation_angle.minimum(), self.rotation_angle.maximum()
        bounds = QLabel(f"{low:g}–{high:g}{self.rotation_angle.suffix()}")
        bounds.setObjectName("rotationAngleRange")
        bounds.setStyleSheet("color: #70635F; font-size: 12px;")
        layout.addSpacing(4)
        layout.addWidget(bounds)
        return controls
