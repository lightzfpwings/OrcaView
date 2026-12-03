"""Browse calculation results and their corresponding molecular geometries."""

from PySide6.QtCore import QItemSelectionModel, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import QTableWidgetItem, QWidget

from orcaview.core.snapshots import SelectionContext
from orcaview.editing.coordinates import CoordinateDefinition, measure
from orcaview.gui.population_dialog import PopulationDialog
from orcaview.gui.population_map import PopulationMap, PopulationStyle, available_populations
from orcaview.gui.result_display import describe, log_filename, report_text, source_file_details
from orcaview.gui.result_explanations import dataset_explanation, property_explanation
from orcaview.gui.result_layout import build_result_layout
from orcaview.gui.result_report_view import ResultReportView
from orcaview.i18n import tr


class FoundationPanel(ResultReportView, QWidget):
    design_requested = Signal(object)
    frame_requested = Signal(object)
    continue_input_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.document = None
        self.selected_snapshot = None
        self._dataset_id = None
        self._selected_ids = []
        self._dataset_items = {}
        self._document_view_key = None
        self._input_path = self._project_path = ""
        self._report = None
        self._log_snapshot = None
        self._standalone = False
        self._log_selection = None
        self._preview_index = 0
        self._opt_runs = ()
        self._curve_dialog = self._irc_dialog = self._neb_dialog = self._mode_dialog = None
        self._preview_appearance = None
        self._series = ()
        self._merged_series = {}
        self._population_id = None
        self._population_style = PopulationStyle()
        self._populations = ()
        build_result_layout(self)

    def set_document(self, document, *, input_path=None, project_path=None):
        snapshots, datasets = document.records()
        if self.document is not document:
            self._input_path = self._project_path = ""
            self._population_id = None
            self._populations = ()
            self._reset_log_plots()
            self._report = None
            self._standalone = False
            self._log_selection = None
        if input_path is not None:
            self._input_path = input_path
        if project_path is not None:
            self._project_path = project_path
        # The two record sets are append-only. Saving under a new name can
        # also change the displayed file without changing either count.
        view_key = len(snapshots), len(datasets), self._input_path, self._project_path
        if self.document is document and self._document_view_key == view_key:
            return
        self._document_view_key = view_key
        previous = self.selected_snapshot.ref if self.selected_snapshot else None
        previous_dataset = self._dataset_id
        self.document = document
        head = next(snapshot for snapshot in reversed(snapshots) if snapshot.ref.frame_id is None)
        has_atoms = bool(head.molecule.atoms)
        if not has_atoms and not self._standalone:
            self._clear_empty_design()
            return
        self.result_contents.show()
        self.result_contents.setEnabled(True)
        self.title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._rebuild_results(snapshots, datasets)
        if self._log_selection is not None:
            self._show_log_selection(*self._log_selection)
            return
        if self._standalone:
            self._show_empty_report()
            return
        if previous_dataset in self._dataset_items and document.dataset(previous_dataset).geometry == previous:
            self.view_dataset(previous_dataset)
        else:
            self._dataset_id = None
            self._show_snapshot(head, retain_selection=True)

    def _clear_empty_design(self):
        self._reset_log_plots()
        self.result_contents.hide()
        self.result_contents.setEnabled(False)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setText(tr("The current design has no atoms."))
        self.title.setToolTip("")
        self._dataset_id = self.selected_snapshot = self._log_snapshot = self._log_selection = None
        self._dataset_items.clear()
        self._series_items = []
        self._merged_series.clear()
        self._series = ()
        with QSignalBlocker(self.datasets), QSignalBlocker(self.spectra), QSignalBlocker(self.atoms):
            self.datasets.setRowCount(0)
            self.spectra.clear()
            self.atoms.setRowCount(0)
        self.viewport.set_molecule(None)
        self._populations = ()
        self._population_id = None
        self.population_button.hide()
        self._select_ids(())
        self.spectrum_preview.set_spectrum(None)
        self.log_model.set_table((), ())
        self._set_result_explanation()
        self.details.clear()
        self.evidence.clear()

    def refresh_document(self):
        if self.document is not None:
            self.set_document(self.document)

    @property
    def showing_independent_log(self):
        return self._standalone

    @property
    def log_report(self):
        return self._report

    def view_geometry(self, ref):
        if self._standalone or not self.result_contents.isEnabled():
            return
        snapshot = self.document.resolve(ref)
        self._dataset_id = None
        with QSignalBlocker(self.datasets):
            self.datasets.clearSelection()
            self.datasets.setCurrentItem(None)
        self._show_snapshot(snapshot)

    def view_dataset(self, dataset_id):
        if self._standalone or not self.result_contents.isEnabled():
            return
        data = self.document.dataset(dataset_id)
        snapshot = self.document.resolve(data.geometry)
        data.validate_geometry(snapshot)
        if dataset_id not in self._dataset_items:
            self.refresh_document()
            if dataset_id not in self._dataset_items:
                return
        self._dataset_id = dataset_id
        item = self._dataset_items[dataset_id]
        with QSignalBlocker(self.datasets):
            if self.datasets.name_item(self.datasets.currentItem()) != item:
                self.datasets.setCurrentItem(item)
        self._show_snapshot(snapshot, data, retain_selection=True)

    def _show_snapshot(self, snapshot, data=None, *, retain_selection=False):
        title = self._show_snapshot_scene(snapshot, data, retain_selection=retain_selection)
        table = self.atoms
        artifacts = data.provenance.parents if data is not None else snapshot.provenance.parents
        details = describe(snapshot, data)
        if self._report is not None and self._report.source in artifacts:
            details += "\n" + report_text(self._report.status)

        series_index = self._merged_series.get(data.dataset_id) if data is not None else None
        if series_index is not None:
            series = self._series[series_index]
            prop = series[0]
            details += "\n" + tr("Source line  ") + f"{prop.line} · {log_filename(self._report)}"
            evidence = source_file_details((self._report.source,))
            explanation = property_explanation(prop)
            if len(series) > 1:
                self._load_property_table(series)
                table, title = self.log_table, report_text(prop.label)
        else:
            if data is None and snapshot.provenance.kind == "schema1-import" and self._input_path:
                # Legacy projects record the container alongside the original input.
                artifacts = tuple(ref for ref in artifacts if ref.format != "orcaview.schema1")
            if data is not None and data.array_ref is not None:
                artifacts += (data.array_ref,)
            evidence = source_file_details(
                artifacts, input_path=self._input_path if data is None else "", project_path=self._project_path)
            explanation = dataset_explanation(data) if data is not None else ""
        self._show_inspector(table, title, details, evidence, explanation=explanation)

    def _show_snapshot_scene(self, snapshot, data=None, *, retain_selection=False):
        self._log_selection = None
        self.geometry_pane.show()
        with QSignalBlocker(self.spectra):
            self.spectra.setCurrentItem(None)
        same_geometry = self.selected_snapshot == snapshot
        previous_ids = tuple(self._selected_ids) if same_geometry and retain_selection else ()
        self.selected_snapshot = snapshot
        if not same_geometry:
            self.viewport.set_molecule(self.document.molecule_with_topology(snapshot))
        self._populations = available_populations(self.document.records()[1], snapshot.ref)
        self.population_button.setVisible(bool(self._populations))
        if data is not None and any(d.dataset_id == data.dataset_id for d in self._populations):
            self._population_id = data.dataset_id
        self._display_population(self._population_id, self._population_style)
        title = self._populate_atoms(snapshot, data)
        self._select_ids(previous_ids)
        return title

    def _clear_population_view(self):
        self._population_id = None
        self._populations = ()
        self.population_button.hide()
        self.viewport.population_map = None
        self.viewport.update()

    def _display_population(self, dataset_id, style):
        data = next((d for d in self._populations if d.dataset_id == dataset_id), None)
        self.viewport.population_map = (PopulationMap(data, self.selected_snapshot, style)
                                        if data is not None and (style.labels or style.color_atoms) else None)
        self.viewport.update()

    def _configure_populations(self):
        if not self._populations:
            return
        default = next((d for d in self._populations if d.kind.endswith("-electrons")), self._populations[0])
        current = next((d for d in self._populations if d.dataset_id == self._population_id), default)
        dialog = PopulationDialog(self._populations, current.dataset_id, self._population_style, self)
        dialog.preview_changed.connect(self._display_population)
        self._display_population(dialog.quantity.currentData(), dialog.style_value())
        if dialog.exec():
            self._population_style = dialog.style_value()
            self.view_dataset(dialog.quantity.currentData())
        else:
            self._display_population(self._population_id, self._population_style)
        dialog.deleteLater()

    def _populate_atoms(self, snapshot, data):
        atom_axis = data is not None and len(data.shape) == 1 and data.axes[0].kind == "atom"
        ids = set(data.axes[0].ids) if atom_axis else set()
        values = dict(zip(data.axes[0].ids, data.values)) if atom_axis and data.values is not None else {}
        self.atoms.setUpdatesEnabled(False)
        self.atoms.blockSignals(True)
        self.atoms.setRowCount(len(snapshot.atom_ids))
        self.atoms.setColumnHidden(2, not atom_axis)
        self.atoms.setHorizontalHeaderItem(2, QTableWidgetItem(tr("Result / {unit}", unit=data.unit) if atom_axis else tr("Result")))
        longest_coordinate = 0
        for row, (atom_id, atom) in enumerate(zip(snapshot.atom_ids, snapshot.molecule.atoms)):
            value = values.get(atom_id)
            if not atom_axis:
                shown = "—"
            elif atom_id not in ids:
                shown = tr("Off-axis")
            elif data.array_ref is not None:
                shown = tr("Not loaded")
            else:
                shown = tr("Missing") if value is None else str(value)
            coordinates = (atom.x, atom.y, atom.z)
            formatted = tuple(f"{v:.6f}" for v in coordinates)
            longest_coordinate = max(longest_coordinate, *map(len, formatted))
            for column, entry in enumerate((str(row + 1), atom.element, shown, *formatted)):
                cell = QTableWidgetItem(entry)
                cell.setData(Qt.ItemDataRole.UserRole, atom_id)
                if column >= 3:
                    cell.setFont(self.atoms.coordinate_font)
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    cell.setToolTip(str(coordinates[column - 3]))
                else:
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    cell.setToolTip(entry)
                self.atoms.setItem(row, column, cell)
        self.atoms.clearSelection()
        self.atoms.fit_columns(longest_coordinate)
        self.atoms.blockSignals(False)
        self.atoms.setUpdatesEnabled(True)
        if atom_axis:
            return tr("Per-atom values / {unit}    ·    Coordinates Å", unit=data.unit)
        return tr("Atomic coordinates / Å")

    def _dataset_changed(self, current, previous):
        item = self.datasets.name_item(current)
        if item is None or item == self.datasets.name_item(previous):
            return
        dataset_id = item.data(Qt.ItemDataRole.UserRole)
        if dataset_id is not None:
            self.view_dataset(dataset_id)
        else:
            index = item.data(Qt.ItemDataRole.UserRole + 1)
            if index is not None:
                self._show_log_selection("property", index)

    def _spectrum_changed(self, current, previous):
        if current is not None:
            index = current.data(0, Qt.ItemDataRole.UserRole)
            if index is not None:
                self._show_log_selection("spectrum", index)

    def _table_selected(self):
        selected = [self.atoms.item(index.row(), 0).data(Qt.ItemDataRole.UserRole)
                    for index in self.atoms.selectionModel().selectedRows()]
        ordered = [atom_id for atom_id in self._selected_ids if atom_id in selected]
        ordered += [atom_id for atom_id in selected if atom_id not in ordered]
        self._select_ids(ordered[-2:], reveal_measurement=True)

    def _viewport_selected(self, indices):
        if self.selected_snapshot is not None:
            self._select_ids([self.selected_snapshot.id_at(index) for index in indices], reveal_measurement=True)

    @property
    def selection_context(self):
        if self.selected_snapshot is None or self._standalone or (self._log_selection is not None and self._log_snapshot is None):
            return None
        return SelectionContext(self.selected_snapshot.ref, tuple(self._selected_ids))

    def _select_ids(self, atom_ids, *, reveal_measurement=False):
        self._selected_ids = list(atom_ids)
        context = self.selection_context
        self.design_button.setEnabled(context is not None)
        snapshot = self.selected_snapshot
        rows = context.indices(snapshot) if context is not None else ()
        with QSignalBlocker(self.atoms):
            self.atoms.clearSelection()
            selection = self.atoms.selectionModel()
            for row in rows:
                selection.select(self.atoms.model().index(row, 0),
                                 QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
            if rows:
                self.atoms.scrollToItem(self.atoms.item(rows[-1], 0))
        self.viewport.selected = list(rows)
        self.viewport.update()
        if len(rows) == 2:
            definition = CoordinateDefinition(snapshot.ref, "distance", context.atom_ids)
            length = measure(snapshot, definition)
            pair = "–".join(f"{snapshot.molecule.atoms[i].element}{i + 1}" for i in rows)
            self.bond_length.setText(tr("Bond length  {pair}  {length:.6f} Å", pair=pair, length=length))
            if reveal_measurement:
                self.inspector_tabs.setCurrentIndex(0)
        else:
            self.bond_length.clear()
        self.bond_length.setVisible(len(rows) == 2)

    def _request_design(self):
        context = self.selection_context
        if context is not None:
            self.design_requested.emit(context.geometry)
