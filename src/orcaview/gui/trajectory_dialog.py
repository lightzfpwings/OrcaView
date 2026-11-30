"""Read-only molecular previews for XYZ trajectories and optimization results."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from orcaview.gui.viewport import MoleculeViewport
from orcaview.i18n import tr


class FramePreview(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.caption = QLabel()
        self.caption.setTextFormat(Qt.TextFormat.PlainText)
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        self.viewport = MoleculeViewport(result_view=True)
        self.viewport.setMinimumSize(270, 205)
        self.viewport.setAccessibleName(tr("Structure preview"))
        layout.addWidget(self.viewport, 1)
        self.reset = QPushButton(tr("Reset view"))
        self.reset.setAutoDefault(False)
        self.reset.clicked.connect(self.viewport.fit)
        layout.addWidget(self.reset, alignment=Qt.AlignmentFlag.AlignLeft)

    def show_structure(self, molecule, caption):
        self.caption.setText(caption)
        self.viewport.set_molecule(molecule, keep_view=True)
        self.reset.setEnabled(molecule is not None)


class TrajectoryDialog(QDialog):
    def __init__(self, path, frames, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Trajectory · {name}", name=path.name))
        self.resize(790, 560)
        self.frames = frames
        layout = QVBoxLayout(self)
        self.preview = FramePreview()
        layout.addWidget(self.preview, 1)

        navigation = QHBoxLayout()
        self.play = QPushButton(tr("Play"))
        self.play.setCheckable(True)
        self.play.setAutoDefault(False)
        self.play.setEnabled(len(frames) > 1)
        navigation.addWidget(self.play)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(1, len(frames))
        self.slider.setTracking(False)
        self.slider.setAccessibleName(tr("Trajectory frame"))
        self.slider.sliderPressed.connect(lambda: self.play.setChecked(False))
        navigation.addWidget(self.slider, 1)
        self.frame_number = QSpinBox()
        self.frame_number.setRange(1, len(frames))
        self.frame_number.setSuffix(f" / {len(frames)}")
        self.frame_number.setKeyboardTracking(False)
        label = QLabel(tr("Trajectory frame"))
        label.setBuddy(self.frame_number)
        navigation.addWidget(label)
        navigation.addWidget(self.frame_number)
        layout.addLayout(navigation)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)

        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self._advance)
        self.play.toggled.connect(self._set_playing)
        self.frame_number.valueChanged.connect(self.slider.setValue)
        self.slider.valueChanged.connect(self._show_frame)
        self._show_frame(1)

    def _show_frame(self, number):
        self.frame_number.setValue(number)
        frame = self.frames[number - 1]
        comment = frame.comment.strip()
        self.preview.show_structure(frame.record.molecule, comment if len(comment) <= 180 else comment[:179] + "…")

    def _set_playing(self, playing):
        self.play.setText(tr("Pause") if playing else tr("Play"))
        if playing:
            if self.slider.value() == self.slider.maximum():
                self.slider.setValue(1)
            self.timer.start()
        else:
            self.timer.stop()

    def _advance(self):
        self.slider.setValue(self.slider.value() + 1)
        if self.slider.value() == self.slider.maximum():
            self.play.setChecked(False)

    def hideEvent(self, event):
        self.play.setChecked(False)
        super().hideEvent(event)
