"""Adjust and export the line profile of a printed stick spectrum."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QFileDialog,
    QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLineEdit, QMenu, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from orcaview.gui.numeric_fields import DecimalField, limit_numeric_cursor
from orcaview.gui.file_dialogs import suggested_file
from orcaview.gui.result_display import report_text
from orcaview.i18n import tr
from orcaview.results.nmr import ShieldingSpectrum, default_shape, plot_source, shielding_elements
from orcaview.results.spectrum_profile import PlotProfile, PlotStyle

from orcaview.gui.spectrum_figure import (
    PROFILE_SHAPES, SpectrumFigure, axis_ticks, choose_spectrum_image, draw_traces, plot_title, save_spectrum_figure,
)
from orcaview.gui.spectrum_sampler import ProfileSampler


class _PlotSpinBox(DecimalField):
    def textFromValue(self, value):
        text = super().textFromValue(value)
        decimal = self.locale().decimalPoint()
        return text.rstrip("0").removesuffix(decimal) if decimal in text else text


def _spin(low, high, decimals, step, value):
    control = _PlotSpinBox()
    control.setMinimumWidth(76)
    control.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    control.setDecimals(decimals)
    control.setRange(low, high)
    control.setSingleStep(step)
    control.setValue(value)
    control.setKeyboardTracking(False)
    return control


class SpectrumPlotDialog(QDialog):
    changed = Signal(object, object, str)

    def __init__(self, table, profile, style, sampler, parent):
        super().__init__(parent)
        self.setObjectName("spectrumPlotDialog")
        self.setWindowTitle(tr("Spectrum plot"))
        available = self.screen().availableGeometry()
        self.resize(min(970, available.width() - 30), min(620, available.height() - 70))
        self.table = table
        self.sampler = sampler
        self.figure = SpectrumFigure()
        self.figure.title = report_text(table.title)
        self.figure.profile = profile
        self.figure.style = style
        self._loading = True
        layout = QVBoxLayout(self)
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        body.addWidget(self.figure, 1)
        panel = QWidget()
        settings = QVBoxLayout(panel)
        settings.setContentsMargins(2, 2, 6, 2)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidgetResizable(True)
        scroll.setWidget(panel)
        scroll.setFixedWidth(265)
        body.addWidget(scroll)
        def group(title):
            box = QGroupBox(tr(title))
            form = QFormLayout(box)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            settings.addWidget(box)
            return form

        self.element = self.reference = None
        if isinstance(profile.source, ShieldingSpectrum):
            form = group("NMR")
            self.element = QComboBox()
            self.element.addItems(shielding_elements(table))
            self.element.setCurrentText(profile.source.element)
            form.addRow(tr("Element"), self.element)
            self.reference = QLineEdit()
            limit_numeric_cursor(self.reference)
            self.reference.setPlaceholderText(tr("Blank for shielding"))
            self.reference.setToolTip(tr("Chemical shift δ = reference shielding − sample shielding."))
            form.addRow(tr("Reference σ (ppm)"), self.reference)
            if profile.source.reference is not None:
                self.reference.setText(str(profile.source.reference))
            self._references = {profile.source.element: self.reference.text()}
            self.element.currentTextChanged.connect(self.change_element)
            self.reference.textChanged.connect(self.change_reference)

        form = group("Line profile")
        self.shape = QComboBox()
        for label, key in PROFILE_SHAPES:
            self.shape.addItem(tr(label), key)
        self.shape.setCurrentIndex(self.shape.findData(profile.shape))
        form.addRow(tr("Shape"), self.shape)
        self.width = _spin(.000001, 1e9, 6, 1, profile.fwhm)
        self.width.setToolTip(tr("Each nucleus contributes one line of equal weight.") if self.element is not None
                              else tr("Each printed strength sets its isolated peak height. FWHM uses the selected axis unit."))
        form.addRow(tr("FWHM"), self.width)
        self.mix = _spin(0, 100, 0, 5, 100 * profile.mix)
        self.mix.setSuffix("%")
        form.addRow(tr("Lorentzian fraction"), self.mix)
        self.sampling = QComboBox()
        for count in (401, 801, 1201, 2401, 4801):
            self.sampling.addItem(str(count), count)
        self.sampling.setCurrentIndex(self.sampling.findData(profile.points))
        form.addRow(tr("Base samples"), self.sampling)
        self.normalize = QCheckBox(tr("Normalize curve height"))
        self.normalize.setChecked(style.normalized)
        self.normalize.setToolTip(tr("Scale both traces by the largest absolute curve value in the displayed range."))
        form.addRow(self.normalize)

        form = group("Horizontal axis")
        self.unit = QComboBox()
        self.unit.addItems(profile.source.units)
        self.unit.setCurrentText(profile.source.unit)
        self.unit.setEnabled(self.unit.count() > 1)
        form.addRow(tr("Unit"), self.unit)
        self.auto_range = QCheckBox(tr("Automatic range"))
        self.auto_range.setChecked(True)
        form.addRow(self.auto_range)
        self.xmin = _spin(-1e15, 1e15, 6, 1, profile.limits[0])
        self.xmax = _spin(-1e15, 1e15, 6, 1, profile.limits[1])
        form.addRow(tr("Minimum"), self.xmin)
        form.addRow(tr("Maximum"), self.xmax)
        self.reverse = QCheckBox(tr("Reverse axis"))
        self.reverse.setChecked(style.reverse)
        form.addRow(self.reverse)

        form = group("Appearance")
        self.layers = QComboBox()
        for label, key in (("Curve and sticks", "both"), ("Curve only", "curve"), ("Sticks only", "sticks")):
            self.layers.addItem(tr(label), key)
        form.addRow(tr("Traces"), self.layers)
        self.grid = QCheckBox(tr("Grid lines"))
        self.grid.setChecked(style.grid)
        form.addRow(self.grid)
        self.color_button = QPushButton()
        self.color_button.setAutoDefault(False)
        self.color_button.setAccessibleName(tr("Curve color"))
        form.addRow(tr("Curve color"), self.color_button)
        self.stroke_width = _spin(.5, 6.0, 1, .5, style.stroke_width)
        self.stroke_width.setSuffix(" px")
        form.addRow(tr("Curve width"), self.stroke_width)
        settings.addStretch()
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.reset_button = QPushButton(tr("Reset settings"))
        self.reset_button.clicked.connect(self.reset)
        actions.addWidget(self.reset_button)
        actions.addStretch()
        self.export_button = QPushButton(tr("Export…"))
        export_menu = QMenu(self.export_button)
        sticks_label = "Nuclear sites (CSV)…" if self.element is not None else "Printed sticks (CSV)…"
        for label, kind in (("Export image…", "image"), ("Sampled curve (CSV)…", "curve"), (sticks_label, "sticks")):
            action = export_menu.addAction(tr(label))
            action.triggered.connect(lambda checked=False, mode=kind: self.choose_export(mode))
        self.export_button.setMenu(export_menu)
        actions.addWidget(self.export_button)
        close = QPushButton(tr("Close"))
        close.clicked.connect(self.close)
        actions.addWidget(close)

        for signal in (self.shape.currentIndexChanged, self.width.valueChanged, self.mix.valueChanged, self.sampling.currentIndexChanged,
                       self.auto_range.toggled, self.xmin.valueChanged, self.xmax.valueChanged):
            signal.connect(self.update_profile)
        for signal in (self.normalize.toggled, self.grid.toggled, self.reverse.toggled,
                       self.layers.currentIndexChanged, self.stroke_width.valueChanged):
            signal.connect(self.update_style)
        self.unit.currentTextChanged.connect(self.change_unit)
        self.color_button.clicked.connect(self.choose_color)
        self._set_unit_controls(profile.source)
        self._loading = False
        self._update_enabled()
        self.update_style()

    def _set_unit_controls(self, source):
        for control in (self.xmin, self.xmax, self.width):
            control.setSingleStep(source.default_fwhm / 10)
        self.width.setSuffix(" " + source.unit)

    def _update_enabled(self):
        self.mix.setEnabled(self.shape.currentData() == "pseudo-voigt")
        self.xmin.setEnabled(not self.auto_range.isChecked())
        self.xmax.setEnabled(not self.auto_range.isChecked())
        curve_visible = self.layers.currentData() != "sticks"
        self.color_button.setEnabled(curve_visible)
        self.stroke_width.setEnabled(curve_visible)

    def _paint(self):
        self.figure.update()
        self.export_button.setEnabled(not self.figure.error)
        self.changed.emit(self.figure.profile, self.figure.style, self.figure.error)

    def update_style(self):
        if self._loading:
            return
        style = self.figure.style
        style.layers = self.layers.currentData()
        style.grid = self.grid.isChecked()
        style.reverse = self.reverse.isChecked()
        style.normalized = self.normalize.isChecked()
        style.stroke_width = self.stroke_width.value()
        self.color_button.setText(style.color.upper())
        swatch = QPixmap(14, 14)
        swatch.fill(QColor(style.color))
        self.color_button.setIcon(QIcon(swatch))
        self._update_enabled()
        self._paint()

    def update_profile(self):
        if self._loading:
            return
        self._update_enabled()
        self.figure.error = ""
        try:
            source = self._source()
            if self.auto_range.isChecked():
                limits = None
            else:
                limits = self.xmin.value(), self.xmax.value()
                if limits[0] >= limits[1]:
                    raise ValueError(tr("The maximum must be greater than the minimum."))
            settings = PlotProfile.setup(source, self.shape.currentData(), self.width.value(), self.mix.value() / 100,
                                         limits, self.sampling.currentData())
        except (ValueError, ArithmeticError) as error:
            self.sampler.cancel()
            self.set_profile(self.figure.profile, tr(str(error)))
            return
        if self.auto_range.isChecked():
            self._loading = True
            self.xmin.setValue(settings.limits[0])
            self.xmax.setValue(settings.limits[1])
            self._loading = False
        self.set_profile(settings, tr("Calculating spectrum…"))
        self.sampler.request(settings)

    def set_profile(self, profile, error):
        self.figure.profile = profile
        self.figure.error = error
        self._paint()

    def _source(self):
        if self.element is None:
            return plot_source(self.table, self.unit.currentText())
        text = self.reference.text().strip()
        try:
            reference = float(text) if text else None
        except ValueError:
            raise ValueError("Enter a finite reference shielding in ppm.") from None
        return plot_source(self.table, element=self.element.currentText(), reference=reference)

    def change_element(self, element):
        if self._loading:
            return
        self._loading = True
        self.reference.setText(self._references.get(element, ""))
        self._loading = False
        self.change_reference()

    def change_reference(self):
        if self._loading:
            return
        text = self.reference.text().strip()
        self._references[self.element.currentText()] = text
        self._loading = True
        self.auto_range.setChecked(True)
        self.reverse.setChecked(bool(text))
        self._loading = False
        self.update_style()
        self.update_profile()

    def change_unit(self, unit):
        if self._loading:
            return
        source = self._source()
        self._loading = True
        self._set_unit_controls(source)
        self.width.setValue(source.default_fwhm)
        self.auto_range.setChecked(True)
        self._loading = False
        self.update_profile()

    def choose_color(self):
        color = QColorDialog.getColor(QColor(self.figure.style.color), self, tr("Curve color"))
        if color.isValid():
            self.figure.style.color = color.name()
            self.update_style()

    def reset(self):
        source = plot_source(self.table)
        self._loading = True
        if self.element is not None:
            self._references.clear()
            self.element.setCurrentText(source.element)
            self.reference.clear()
        self.unit.setCurrentText(source.unit)
        self._set_unit_controls(source)
        self.shape.setCurrentIndex(self.shape.findData(default_shape(source)))
        self.width.setValue(source.default_fwhm)
        self.mix.setValue(50)
        self.sampling.setCurrentIndex(self.sampling.findData(1201))
        self.normalize.setChecked(False)
        self.auto_range.setChecked(True)
        self.reverse.setChecked(source.reversed_axis)
        self.layers.setCurrentIndex(0)
        self.grid.setChecked(True)
        self.figure.style.color = PlotStyle.color
        self.stroke_width.setValue(PlotStyle.stroke_width)
        self._loading = False
        self.update_profile()
        self.update_style()

    def choose_export(self, kind):
        if kind in ("image", "png"):
            self.figure.export_image(self)
            return
        name = suggested_file(self, f"{self.table.kind}-{kind}", ".csv")
        target, _ = QFileDialog.getSaveFileName(self, tr("Export spectrum"), name, "CSV (*.csv)")
        if target:
            try:
                self.save_export(target, kind)
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, tr("Export spectrum"), str(error))

    def save_export(self, filename, kind):
        save_spectrum_figure(self.figure, filename, kind)
