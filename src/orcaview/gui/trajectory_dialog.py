"""Read-only molecular previews for XYZ trajectories and optimization results."""

from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from orcaview.gui.numeric_fields import IntegerField
from orcaview.gui.view_controls import axis_view_controls
from orcaview.gui.viewport import MoleculeViewport
from orcaview.core.provenance import ArtifactRef, Provenance
from orcaview.i18n import tr
from orcaview.io.structure_record import StructureRecord


@dataclass(frozen=True)
class FrameSelection:
    record: StructureRecord
    provenance: Provenance
    job: str = ""


def result_frame_selection(molecule, frame, report_source, energy_line, job, *, energy_source=None):
    """Retain the exact coordinate source and the associated energy observation."""
    coordinate_source = frame.trajectory_source or report_source
    if coordinate_source is None:
        return None
    energy_source = energy_source or report_source
    parents = tuple(dict.fromkeys(source for source in (coordinate_source, energy_source, report_source)
                                  if source is not None))
    location = (("geometry_line", str(frame.geometry_line)) if frame.geometry_line is not None
                else ("trajectory_frame", str(frame.trajectory_frame)))
    parameters = [location, ("energy_line", str(energy_line))]
    if job:
        parameters.append(("job", job))
    origin = Provenance("trajectory-frame", parents=parents, parameters=tuple(parameters))
    return FrameSelection(StructureRecord(molecule), origin, job)


class FramePreview(QWidget):
    frame_requested = Signal(object)

    def __init__(self):
        super().__init__()
        self._selection = None
        self._preview_row = self._selected_row = None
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
        controls = QHBoxLayout()
        controls.addWidget(self.reset)
        self.axis_controls = axis_view_controls(lambda: self.viewport)
        controls.addWidget(self.axis_controls)
        controls.addStretch(1)
        self.use_frame_button = QPushButton(tr("Use this frame for a new task"))
        self.use_frame_button.setAutoDefault(False)
        self.use_frame_button.setEnabled(False)
        self.use_frame_button.clicked.connect(self._request_frame)
        controls.addWidget(self.use_frame_button)
        layout.addLayout(controls)

    def show_structure(self, molecule, caption, *, selection=None, row=None):
        self.caption.setText(caption)
        self.viewport.set_molecule(molecule, keep_view=True)
        self.reset.setEnabled(molecule is not None)
        self.axis_controls.setEnabled(molecule is not None)
        self._selection = selection if molecule is not None else None
        self._preview_row = row
        self._sync_frame_button()

    def select_row(self, row):
        self._selected_row = row
        self._sync_frame_button()

    def _sync_frame_button(self):
        self.use_frame_button.setEnabled(self._selection is not None and self._preview_row == self._selected_row)

    def _request_frame(self):
        if self.use_frame_button.isEnabled():
            self.frame_requested.emit(self._selection)


class TrajectoryDialog(QDialog):
    frame_requested = Signal(object)

    def __init__(self, path, frames, parent=None, *, source=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Trajectory · {name}", name=path.name))
        self.resize(790, 560)
        self.frames = frames
        self.source = source or ArtifactRef("xyz-trajectory", str(path.absolute()))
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
        self.frame_number = IntegerField()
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
        self.preview.frame_requested.connect(self._use_frame)
        self.frame_number.valueChanged.connect(self.slider.setValue)
        self.slider.valueChanged.connect(self._show_frame)
        self._show_frame(1)

    def _show_frame(self, number):
        self.frame_number.setValue(number)
        frame = self.frames[number - 1]
        comment = frame.comment.strip()
        origin = Provenance("trajectory-frame", parents=(self.source, *frame.record.auxiliary_sources),
                            parameters=(("trajectory_frame", str(number)), ("unit_source", frame.record.unit_source)))
        self.preview.show_structure(frame.record.molecule, comment if len(comment) <= 180 else comment[:179] + "…",
                                    selection=FrameSelection(frame.record, origin))

    def _use_frame(self, selection):
        self.play.setChecked(False)
        self.frame_requested.emit(selection)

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
