"""Interactive real-space fields, atomic populations and natural bond orbitals."""

from concurrent.futures import CancelledError, ThreadPoolExecutor
import csv
from dataclasses import asdict, replace
from io import StringIO
import json
from pathlib import Path
from threading import Event

from PySide6.QtCore import QSignalBlocker, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from orcaview.cli_io import check_output
from orcaview.gui.numeric_fields import DecimalField
from orcaview.gui.file_dialogs import suggested_file
from orcaview.gui.orbital_viewport import OrbitalViewport
from orcaview.i18n import diagnostic_text, tr
from orcaview.io.atomic_file import write_bytes
from orcaview.io.cube_export import write_field_cube
from orcaview.io.esp_surface_export import write_esp_ply
from orcaview.results.electrostatic_surface import map_esp_surface, prepare_esp_surface
from orcaview.results.field_catalog import DEFAULT_DENSITY_LEVEL, DEFAULT_ESP_LIMIT, ESP_BLUE, ESP_RED, FIELD_SPECS
from orcaview.results.localization_fields import FIELDS, field_cube
from orcaview.results.natural_bonds import natural_bonds
from orcaview.results.orbital_surface import make_cube_surface, make_orbital_surface
from orcaview.results.wavefunction_density import OccupiedSpace, atomic_populations


def _number(minimum, maximum, value, step, decimals=2):
    box = DecimalField()
    box.setDecimals(decimals)
    box.setRange(minimum, maximum)
    box.setSingleStep(step)
    box.setValue(value)
    box.setKeyboardTracking(False)
    return box


def _table():
    table = QTableWidget()
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setAlternatingRowColors(True)
    table.verticalHeader().hide()
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    return table


def _fill(table, headers, rows):
    table.clearContents()
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels([tr(h) for h in headers])
    table.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            table.setItem(i, j, QTableWidgetItem(str(value)))


def _form_page(tabs, name):
    page = QWidget()
    layout = QVBoxLayout(page)
    form = QFormLayout()
    layout.addLayout(form)
    tabs.addTab(page, tr(name))
    return form, layout


class WavefunctionDialog(QDialog):
    def __init__(self, wave, source=None, parent=None):
        super().__init__(parent)
        self.wave, self.source = wave, source
        self.cube = self.populations = self.bonds = None
        self.potential = self.esp_surface = None
        self._default_margin = True
        self._row_ids = []
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="orcaview-wavefunction")
        self._future = self._cancel = self._operation = None
        self._timer = QTimer(self)
        self._timer.setInterval(35)
        self._timer.timeout.connect(self._finish)
        self.setWindowTitle(tr("Wavefunction analysis") + " · " + wave.molecule.name)
        self.resize(1000, 635)
        layout = QVBoxLayout(self)
        panes = QSplitter(Qt.Orientation.Horizontal)
        self.tabs = QTabWidget()
        panes.addWidget(self.tabs)
        self.viewport = OrbitalViewport()
        self.viewport.set_molecule(wave.molecule)
        if isinstance(getattr(parent, "viewport", None), OrbitalViewport):
            self.viewport.copy_orientation_from(parent.viewport)
            self.viewport.set_phase_colors(parent.colors)
            self.viewport.set_fast_interaction(parent.viewport.fast_interaction)
        panes.addWidget(self.viewport)
        panes.setChildrenCollapsible(False)
        panes.setSizes([420, 570])
        layout.addWidget(panes, 1)

        form, body = _form_page(self.tabs, "Real-space fields")
        self.field = QComboBox()
        for key, label in FIELDS.items():
            self.field.addItem(tr(label), key)
        self.field.insertItem(2, tr("ESP on electron density surface"), "surface-esp")
        self.field.setItemData(self.field.findData("charge-density"),
                               tr("Electronic charge is −e per electron. Nuclear point charges enter the ESP."),
                               Qt.ItemDataRole.ToolTipRole)
        self.spacing = _number(.025, 2., .20, .025, 3)
        self.padding = _number(.10, 20., 2., .25)
        self.level = _number(.00001, 1., .75, .05, 5)
        for label, box in (("Field", self.field), ("Grid spacing (Å)", self.spacing),
                           ("Grid margin (Å)", self.padding), ("Isovalue", self.level)):
            form.addRow(tr(label), box)
        self.field_form = form
        self.level_label = form.labelForField(self.level)
        self.color_limit = _number(.0001, 100., DEFAULT_ESP_LIMIT, .01, 4)
        form.addRow(tr("ESP color limit ± (Eh/e)"), self.color_limit)
        self.legend = QWidget()
        legend = QVBoxLayout(self.legend)
        legend.setContentsMargins(0, 4, 0, 4)
        bar = QFrame()
        bar.setFixedHeight(12)
        bar.setStyleSheet(f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
                          f"stop:0 rgb{ESP_RED}, stop:0.5 white, stop:1 rgb{ESP_BLUE});")
        legend.addWidget(bar)
        marks = QHBoxLayout()
        self.red_mark, self.blue_mark = QLabel(), QLabel()
        marks.addWidget(self.red_mark)
        marks.addStretch()
        marks.addWidget(QLabel("0"))
        marks.addStretch()
        marks.addWidget(self.blue_mark)
        legend.addLayout(marks)
        body.addWidget(self.legend)
        self.legend.hide()
        form.setRowVisible(self.color_limit, False)
        self.field_info = QLabel()
        self.field_info.setWordWrap(True)
        body.addWidget(self.field_info)
        body.addStretch()

        form, body = _form_page(self.tabs, "Charges and spin")
        self.method = QComboBox()
        for key, label in (("mulliken", "Mulliken"), ("lowdin", "Löwdin"), ("npa", "Natural population (NPA)")):
            self.method.addItem(tr(label), key)
        form.addRow(tr("Method"), self.method)
        self.pop_table = _table()
        body.addWidget(self.pop_table, 1)
        self.pop_info = QLabel()
        self.pop_info.setWordWrap(True)
        body.addWidget(self.pop_info)

        form, body = _form_page(self.tabs, "Natural bond orbitals")
        self.threshold = _number(.501, 1., .95, .01, 3)
        form.addRow(tr("Minimum occupancy fraction"), self.threshold)
        self.bond_view = QComboBox()
        for key, label in (("bonds", "Lewis and antibonding orbitals"), ("all", "All orbitals"),
                           ("e2", "Donor–acceptor E(2)")):
            self.bond_view.addItem(tr(label), key)
        form.addRow(tr("Show"), self.bond_view)
        self.bond_table = _table()
        body.addWidget(self.bond_table, 1)
        self.bond_info = QLabel()
        self.bond_info.setWordWrap(True)
        body.addWidget(self.bond_info)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        self.calculate = QPushButton(tr("Calculate"))
        self.save = QPushButton(tr("Export…"))
        self.cancel = QPushButton(tr("Cancel calculation"))
        close = QPushButton(tr("Close"))
        for button in (self.calculate, self.save, self.cancel):
            buttons.addWidget(button)
        buttons.addStretch()
        buttons.addWidget(close)
        layout.addLayout(buttons)

        self.spin_only = wave.complete_spin_density
        try:
            space = OccupiedSpace(wave)
        except ValueError:
            space = None
        self.has_spin = space is not None and space.spin is not None
        for i in range(self.field.count()):
            key = self.field.itemData(i)
            item = self.field.model().item(i)
            try:
                if space is None:
                    raise ValueError("A complete electron-density wavefunction is required.")
                space.require_field("esp" if key == "surface-esp" else key)
                if key in ("esp", "surface-esp") and wave.core_electrons is None:
                    raise ValueError("Electrostatic potential requires known effective nuclear charges.")
            except ValueError as exc:
                item.setEnabled(False)
                item.setToolTip(diagnostic_text(exc))
        if self.spin_only:
            self.method.model().item(self.method.findData("npa")).setEnabled(False)
        self.calculate.clicked.connect(self._calculate)
        self.save.clicked.connect(self._export)
        self.cancel.clicked.connect(self._cancel_clicked)
        close.clicked.connect(self.reject)
        self.tabs.currentChanged.connect(self._page_changed)
        self.field.currentIndexChanged.connect(self._field_changed)
        self.spacing.valueChanged.connect(self._clear_field)
        self.padding.valueChanged.connect(self._margin_changed)
        self.color_limit.valueChanged.connect(self._color_changed)
        self.level.valueChanged.connect(self._field_surface)
        self.method.currentIndexChanged.connect(self._clear_populations)
        self.threshold.valueChanged.connect(self._clear_bonds)
        self.bond_view.currentIndexChanged.connect(self._show_bonds)
        self.bond_table.currentCellChanged.connect(self._bond_surface)
        if not self.has_spin:
            self.field.setCurrentIndex(self.field.findData("spin-density" if self.spin_only else "density"))
        self._page_changed()

    def _stop(self):
        self._timer.stop()
        if self._cancel:
            self._cancel.set()
        if self._future:
            self._future.cancel()
        self._future = self._cancel = self._operation = None

    def _cancel_clicked(self):
        self._stop()
        self.status.setText(tr("Calculation cancelled."))
        self._buttons()

    def _page_changed(self):
        self._stop()
        self.viewport.set_surface(None)
        index = self.tabs.currentIndex()
        self.viewport.setVisible(index != 1)
        self.status.clear()
        if index == 0:
            if self.esp_surface is not None:
                self.viewport.set_surface(self.esp_surface)
            else:
                self._field_surface()
        elif index == 2:
            self._bond_surface()
        self._buttons()

    def _buttons(self):
        page = self.tabs.currentIndex()
        busy = self._future is not None
        supported = (page != 2 or self.has_spin) and (page != 0 or
                     self.field.model().item(self.field.currentIndex()).isEnabled())
        self.calculate.setEnabled(supported and not busy)
        self.cancel.setEnabled(busy)
        field_ready = self.cube is not None
        if self.field.currentData() == "surface-esp":
            field_ready = bool(self.esp_surface and self.esp_surface.faces)
        self.save.setEnabled(not busy and (field_ready, self.populations is not None, self.bonds is not None)[page])
        if not supported:
            message = (self.field.currentData(Qt.ItemDataRole.ToolTipRole) if page == 0 else
                       tr("Spin occupations are unavailable in this spatial orbital set. Open the canonical wavefunction."))
            self.status.setText(message)

    def _field_changed(self):
        key = self.field.currentData()
        mapped = key == "surface-esp"
        self.field_form.setRowVisible(self.color_limit, mapped)
        self.legend.setVisible(mapped)
        self.level_label.setText(tr("Density isovalue (e/bohr³)") if mapped else tr("Isovalue"))
        if self._default_margin:
            with QSignalBlocker(self.padding):
                self.padding.setValue(3. if mapped else 2.)
        with QSignalBlocker(self.level):
            self.level.setMaximum(1. if key in ("elf", "lol") else 1e5)
            self.level.setSingleStep(.0005 if mapped else .05 if key in ("elf", "lol") else .005)
            self.level.setValue(DEFAULT_DENSITY_LEVEL if mapped else FIELD_SPECS[key].level)
        self._clear_field()
        if mapped:
            self._color_changed()

    def _margin_changed(self):
        self._default_margin = False
        self._clear_field()

    def _color_changed(self):
        limit = self.color_limit.value()
        self.red_mark.setText(f"−{limit:g}")
        self.blue_mark.setText(f"+{limit:g} Eh/e")
        if self.esp_surface is not None:
            self.esp_surface = replace(self.esp_surface, color_limit=limit)
            self.viewport.set_surface(self.esp_surface)

    def _clear_field(self):
        self._stop()
        self.cube = None
        self.potential = self.esp_surface = None
        self.viewport.set_surface(None)
        self.field_info.clear()
        self.status.clear()
        self._buttons()

    def _clear_populations(self):
        self._stop()
        self.populations = None
        self.pop_table.setRowCount(0)
        self.pop_info.clear()
        self.status.clear()
        self._buttons()

    def _clear_bonds(self):
        self._stop()
        self.bonds = None
        self._row_ids = []
        self.bond_table.setRowCount(0)
        self.viewport.set_surface(None)
        self.bond_info.clear()
        self.status.clear()
        self._buttons()

    def _start(self, operation, function, *args):
        self._stop()
        self._operation, self._cancel = operation, Event()
        self._future = self._pool.submit(function, *args, cancel=self._cancel)
        self.status.setText(tr("Calculating…"))
        self._buttons()
        self._timer.start()

    def _calculate(self):
        page = self.tabs.currentIndex()
        if page == 0 and self.field.currentData() == "surface-esp":
            self._start("map-data", prepare_esp_surface, self.wave, self.spacing.value(), self.padding.value())
        elif page == 0:
            self._start("cube", field_cube, self.wave, self.field.currentData(), self.spacing.value(), self.padding.value())
        elif page == 1:
            self._start("populations", atomic_populations, self.wave, self.method.currentData())
        else:
            self._start("nbo", natural_bonds, self.wave, self.threshold.value())

    def _field_surface(self):
        if self.cube is not None and self.tabs.currentIndex() == 0:
            self.viewport.set_surface(None)
            if self.potential is not None:
                self.esp_surface = None
                self.field_info.clear()
                self._start("mapped", map_esp_surface, self.cube, self.potential, self.level.value(), self.color_limit.value())
            else:
                self._start("surface", make_cube_surface, self.cube, 0, self.level.value())

    def _bond_surface(self):
        self.viewport.set_surface(None)
        index = self.bond_table.currentRow()
        if self.bonds is not None and 0 <= index < len(self._row_ids) and self.tabs.currentIndex() == 2:
            self._start("surface", make_orbital_surface, self.bonds.wave, self._row_ids[index], .05)

    def _finish(self, wait=False):
        if self._future is None or (not wait and not self._future.done()):
            return
        future, operation = self._future, self._operation
        self._future = self._operation = self._cancel = None
        self._timer.stop()
        self.status.clear()
        try:
            result = future.result()
            if operation == "map-data":
                self.cube, self.potential = result
                self.viewport.set_grid_center(self.cube.grid)
                self._field_surface()
            elif operation == "cube":
                self.cube = result
                field = result.fields[0]
                unit = tr(FIELD_SPECS[self.field.currentData()].unit)
                self.field_info.setText(tr("Grid {shape} · range {low} to {high} ({unit})",
                                           shape=" × ".join(map(str, result.grid.shape)), low=f"{field.minimum:.6g}",
                                           high=f"{field.maximum:.6g}", unit=unit))
                self.viewport.set_grid_center(result.grid)
                self._field_surface()
            elif operation == "populations":
                self.populations = result
                self._show_populations()
            elif operation == "nbo":
                self.bonds = result
                self._show_bonds()
            elif operation in ("surface", "mapped"):
                if operation == "mapped":
                    self.esp_surface = result = replace(result, color_limit=self.color_limit.value())
                    if result.potential:
                        self.field_info.setText(tr("Surface ESP {low} to {high} Eh/e", low=f"{min(result.potential):.5f}",
                                                   high=f"{max(result.potential):.5f}"))
                self.viewport.set_surface(result)
                if result.clipped:
                    self.status.setText(tr("The surface reaches the edge of the sampled grid."))
                elif not result.faces:
                    self.status.setText(tr("No surface at this isovalue."))
        except (ValueError, OSError, ArithmeticError, RuntimeError, MemoryError, CancelledError) as exc:
            self.status.setText(diagnostic_text(exc) or tr("Calculation cancelled."))
        self._buttons()

    def _show_populations(self):
        rows = self.populations
        def fmt(value):
            return "—" if value is None else f"{value:.6f}"
        _fill(self.pop_table, ("Atom", "Charge (e)", "Spin (α − β)", "Electrons", "α", "β"),
              [(f"{r.element} {r.atom}", *map(fmt, (r.charge, r.spin, r.electrons, r.alpha, r.beta))) for r in rows])
        def total(name):
            values = [getattr(r, name) for r in rows]
            return None if None in values else sum(values)
        self.pop_info.setText(tr("Total charge {charge} e · total spin {spin}", charge=fmt(total("charge")),
                                 spin=fmt(total("spin"))))

    def _show_bonds(self):
        if self.bonds is None:
            return
        self._stop()
        self.status.clear()
        result, mode = self.bonds, self.bond_view.currentData()
        self._row_ids = []
        with QSignalBlocker(self.bond_table):
            if mode == "e2":
                headers = ("Donor", "Acceptor", "Spin", "E(2) (kcal/mol)", "Gap (Eh)", "|Fij| (Eh)")
                rows = [(r.donor, r.acceptor, tr(r.channel), f"{r.energy_kcal_mol:.3f}", f"{r.gap_hartree:.5f}",
                         f"{r.coupling_hartree:.5f}") for r in result.interactions]
            else:
                headers = ("#", "Type", "Atoms", "Spin", "Occupancy (e)", "Polarization (%)")
                rows = []
                for r in result.orbitals:
                    if mode == "bonds" and r.kind == "Residual":
                        continue
                    atoms = "–".join(f"{self.wave.molecule.atoms[i-1].element} {i}" for i in r.atoms)
                    rows.append((r.number, tr(r.kind), atoms, tr(r.channel), f"{r.occupancy:.5f}",
                                 " / ".join(f"{100*w:.1f}" for w in r.polarization)))
                    self._row_ids.append(r.number-1)
            _fill(self.bond_table, headers, rows)
            if mode != "e2":
                types = {"CR": "Core orbital", "LP": "Lone pair", "BD": "Bonding orbital",
                         "BD*": "Antibonding orbital", "Residual": "Remaining one-center orbital"}
                for i, index in enumerate(self._row_ids):
                    self.bond_table.item(i, 1).setToolTip(tr(types[result.orbitals[index].kind]))
            self.bond_table.clearSelection()
            if rows:
                selected = next((i for i, row in enumerate(self._row_ids)
                                 if result.orbitals[row].kind == "BD"), 0)
                self.bond_table.setCurrentCell(selected, 0)
                self.bond_table.selectRow(selected)
        self.bond_info.setText(tr("One- and two-center search · Lewis {lewis} e · non-Lewis {rest} e",
                                  lewis=f"{result.lewis_electrons:.5f}",
                                  rest=f"{result.total_electrons-result.lewis_electrons:.5f}"))
        if mode == "e2":
            self.status.setText(tr("Interactions with E(2) ≥ 0.5 kcal/mol.") if result.has_fock else
                                tr("E(2) requires a complete canonical MO energy spectrum."))
        self._bond_surface()
        self._buttons()

    def _export(self):
        page = self.tabs.currentIndex()
        ext, display = ((".cube", "Gaussian Cube (*.cube)"), (".csv", "CSV (*.csv)"), (".json", "JSON (*.json)"))[page]
        key = (self.field.currentData(), self.method.currentData(), "nbo")[page]
        if page == 0 and key == "surface-esp":
            ext, display = ".ply", "PLY (*.ply)"
        path, _ = QFileDialog.getSaveFileName(self, tr("Export…"), suggested_file(self, self.wave.molecule.name+"-"+key, ext), display)
        if not path:
            return
        try:
            check_output(self.source, path)
            if page == 0 and key == "surface-esp":
                self._start("export", write_esp_ply, Path(path), self.esp_surface, self.level.value())
            elif page == 0:
                self._start("export", write_field_cube, Path(path), self.cube, self.wave.core_electrons)
            elif page == 1:
                rows = [asdict(r) for r in self.populations]
                stream = StringIO(newline="")
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
                write_bytes(path, stream.getvalue().encode("utf-8"))
            else:
                write_bytes(path, (json.dumps(self.bonds.report(), indent=2) + "\n").encode("utf-8"))
        except (ValueError, OSError) as exc:
            self.status.setText(diagnostic_text(exc))

    def done(self, result):
        self._stop()
        self._pool.shutdown(wait=False, cancel_futures=True)
        self.viewport.release_renderer()
        super().done(result)
