"""File-level properties, spectra and trajectory dialogs in the Result workspace."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QTreeWidgetItem

from orcaview.gui.file_dialogs import set_document_directory
from orcaview.gui.irc_dialog import IrcDialog
from orcaview.gui.neb_dialog import NebDialog
from orcaview.gui.normal_mode_dialog import NormalModeDialog
from orcaview.gui.optimization_curve import OptimizationCurveDialog
from orcaview.gui.result_display import (
    dataset_grid_names, display_file_name, geometry_name, log_filename, log_overview_status, log_property_series,
    log_reference_snapshot, matched_energy_lines, property_context_qualifiers, property_names, qualify_result_names,
    report_text, source_file_details,
)
from orcaview.gui.result_explanations import property_explanation, spectrum_explanation
from orcaview.i18n import tr
from orcaview.results.optimization import optimization_runs


_COMPACT_DETAIL_ROWS = 5


class ResultReportView:
    """Display observations from the active ORCA report."""

    def set_preview_appearance(self, settings, colors):
        self._preview_appearance = settings, colors
        if self._mode_dialog is not None:
            self._mode_dialog.viewport.set_appearance(settings, colors)
        if self._curve_dialog is not None:
            self._curve_dialog.preview.viewport.set_appearance(settings, colors)
        if self._irc_dialog is not None:
            self._irc_dialog.preview.viewport.set_appearance(settings, colors)
        if self._neb_dialog is not None:
            self._neb_dialog.preview.viewport.set_appearance(settings, colors)

    def _reset_log_plots(self):
        for dialog in (self._curve_dialog, self._irc_dialog, self._neb_dialog, self._mode_dialog):
            if dialog is not None:
                dialog.close()
                dialog.deleteLater()
        self._curve_dialog = self._irc_dialog = self._neb_dialog = self._mode_dialog = None
        self._opt_runs = ()
        self.curve_button.hide()
        self.irc_button.hide()
        self.neb_button.hide()
        self.modes_button.hide()
        self.continue_input_button.hide()

    def _open_curve(self):
        if not self._opt_runs:
            return
        if self._curve_dialog is None:
            self._curve_dialog = OptimizationCurveDialog(self._opt_runs, self, frames=self._report.optimization_frames,
                                                         source=self._report.source)
            self._curve_dialog.preview.frame_requested.connect(self.frame_requested.emit)
            if self._preview_appearance is not None:
                self._curve_dialog.preview.viewport.set_appearance(*self._preview_appearance)
        self._curve_dialog.show()
        self._curve_dialog.raise_()
        self._curve_dialog.activateWindow()

    def _open_irc(self):
        if not self._report or not self._report.irc_paths:
            return
        if self._irc_dialog is None:
            self._irc_dialog = IrcDialog(self._report.irc_paths, self, source=self._report.source)
            self._irc_dialog.preview.frame_requested.connect(self.frame_requested.emit)
            if self._preview_appearance is not None:
                self._irc_dialog.preview.viewport.set_appearance(*self._preview_appearance)
        self._irc_dialog.show()
        self._irc_dialog.raise_()
        self._irc_dialog.activateWindow()

    def _open_neb(self):
        if not self._report or not self._report.neb_paths:
            return
        if self._neb_dialog is None:
            self._neb_dialog = NebDialog(self._report.neb_paths, self, source_name=log_filename(self._report),
                                         source=self._report.source)
            self._neb_dialog.preview.frame_requested.connect(self.frame_requested.emit)
            if self._preview_appearance is not None:
                self._neb_dialog.preview.viewport.set_appearance(*self._preview_appearance)
        self._neb_dialog.show()
        self._neb_dialog.raise_()
        self._neb_dialog.activateWindow()

    def _open_modes(self, frequency_line=None, mode_index=None):
        if not self._report or not self._report.normal_modes:
            return
        if self._mode_dialog is None:
            self._mode_dialog = NormalModeDialog(self._report.normal_modes, parent=self,
                                                 frequency_line=frequency_line, mode_index=mode_index)
            self._mode_dialog.setProperty("documentDirectory", self.spectrum_preview.property("documentDirectory"))
            if self._preview_appearance is not None:
                self._mode_dialog.viewport.set_appearance(*self._preview_appearance)
        elif frequency_line is not None:
            self._mode_dialog.select_mode(frequency_line, mode_index)
        self._mode_dialog.show()
        self._mode_dialog.raise_()
        self._mode_dialog.activateWindow()

    def _open_frequency_row(self, index):
        if self._log_selection is None or self._log_selection[0] != "spectrum" or not index.isValid():
            return
        table = self._report.spectra[self._log_selection[1]]
        if table.kind == "vibrations":
            number = table.rows[index.row()][0]
            if any(group.frequency_line == table.source_line and any(mode.index == number for mode in group.modes)
                   for group in self._report.normal_modes):
                self._open_modes(table.source_line, number)

    def set_log_report(self, report, *, standalone=False, opened_path=None):
        """Show the output file's own results, optionally without any molecular context."""
        if report is None and self._report is None:
            set_document_directory(self.spectrum_preview, None)
            return
        if report is not self._report:
            self._preview_index = 0
            self._reset_log_plots()
        self._report = report
        self._standalone = report is not None and standalone
        source = (opened_path or report.source.path_hint) if self._standalone else None
        set_document_directory(self.spectrum_preview, source)
        self._log_selection = None
        if self.document is not None and not self.document.head.molecule.atoms and not self._standalone:
            self._clear_empty_design()
            return
        self.result_contents.setVisible(True)
        self.result_contents.setEnabled(True)
        self.title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        records = self.document.records() if self.document is not None and not self._standalone else ((), ())
        self._rebuild_results(*records)
        if self._dataset_id in self._dataset_items:
            self.view_dataset(self._dataset_id)
        elif self._series:
            self.datasets.setCurrentItem(self._series_items[0])
        elif report is not None and report.spectra:
            self.spectra.setCurrentItem(self.spectra.topLevelItem(0))
        elif self._standalone:
            self._show_empty_report()
        elif self.document is not None:
            ref = self.selected_snapshot.ref if self.selected_snapshot is not None else self.document.head.ref
            self.view_geometry(ref)
        else:
            self._set_result_explanation()

    def _rebuild_results(self, snapshots, datasets):
        report = self._report
        self.continue_input_button.setVisible(bool(report and report.input_settings))
        self._opt_runs = optimization_runs(report)
        self.curve_button.setVisible(bool(self._opt_runs))
        self.irc_button.setVisible(bool(report and report.irc_paths))
        self.neb_button.setVisible(bool(report and report.neb_paths))
        modes = report.normal_modes if report else ()
        has_frequencies = bool(report and any(t.kind in ("vibrations", "ir", "raman") for t in report.spectra))
        self.modes_button.setVisible(bool(modes) or has_frequencies)
        self.modes_button.setEnabled(bool(modes))
        self.modes_button.setToolTip(tr("Animate the printed normal-mode displacements.") if modes else
                                     tr("This report has frequencies but no complete displacement vectors and matching geometry."))
        if self._standalone:
            datasets = ()
        self.geometry_pane.setVisible(not self._standalone)
        path = report.source.path_hint if report is not None else ""
        fallback = tr("Result")
        if not self._standalone:
            path = self._project_path or self._input_path or path
            if snapshots:
                fallback = self.document.head.molecule.name
                if not path:
                    path = next((ref.path_hint for ref in snapshots[0].provenance.parents if ref.path_hint), "")
        self.title.setText(display_file_name(path, fallback))
        self.title.setToolTip(str(path or fallback))
        self._series = log_property_series(report) if report is not None else ()
        self._log_snapshot = (log_reference_snapshot(snapshots, report.source)
                              if report is not None and not self._standalone else None)
        spectra = report.spectra if report is not None else ()
        self.spectrum_preview.set_spectrum(spectra[self._preview_index] if spectra else None)
        self._series_items = []
        self._merged_series = {}
        self._dataset_items = {}
        filename = log_filename(report) if report is not None else ""
        energies = matched_energy_lines(datasets, report.source) if report is not None else {}
        qualifiers = property_context_qualifiers(self._series)
        with QSignalBlocker(self.datasets), QSignalBlocker(self.spectra):
            self.datasets.setRowCount(0)
            self.spectra.clear()
            for index, series in enumerate(self._series):
                prop = series[0]
                names = property_names(prop.label)
                value = f"{prop.value} {prop.unit}".rstrip()
                location = filename + " · " + tr("Line {value}", value=prop.line)
                tooltip = "\n".join(filter(None, (f"{tr(prop.group)} · {names[0]}  {value}",
                                                  report_text(prop.context), location)))
                name, short_name = qualify_result_names(names, qualifiers.get((prop.label, prop.unit, prop.context)))
                item = self.datasets.add_result(name, value, short_name=short_name, tooltip=tooltip)
                self._series_items.append(item)
                energy = energies.get(prop.line)
                if energy is not None:
                    self._merged_series[energy.dataset_id] = index
                    self._dataset_items[energy.dataset_id] = item
                    item.setData(Qt.ItemDataRole.UserRole, energy.dataset_id)
                else:
                    item.setData(Qt.ItemDataRole.UserRole + 1, index)
            for data in sorted(datasets, key=lambda d: (d.kind != "energy", bool(d.shape))):
                if data.dataset_id in self._dataset_items:
                    continue
                if (report is not None and data.kind == "mulliken-charge"
                        and data.values is None and data.missing_reason
                        and data.provenance.kind == "orca-native-import"):
                    continue
                context = dict(data.provenance.parameters).get("population_series", "")
                name, short_name = qualify_result_names(dataset_grid_names(data), report_text(context) if context else "")
                if data.array_ref is not None:
                    value = tr("Not loaded")
                elif data.values is None or all(v is None for v in data.values):
                    value = tr("All values missing")
                elif not data.shape:
                    value = f"{data.values[0]} {data.unit}".rstrip()
                elif len(data.axes) == 1 and data.axes[0].kind == "atom":
                    value = tr("{count} atoms", count=data.shape[0])
                else:
                    value = tr("{count} items", count=" × ".join(map(str, data.shape)))
                if data.missing_reason and value != tr("All values missing"):
                    value += tr(" (some values missing)")
                tooltip = "\n".join(filter(None, (f"{name}  {value}", tr("Unit  {unit}", unit=data.unit) if data.shape else "",
                                                  data.missing_reason, geometry_name(data.geometry))))
                item = self.datasets.add_result(name, value, short_name=short_name, tooltip=tooltip)
                item.setData(Qt.ItemDataRole.UserRole, data.dataset_id)
                self._dataset_items[data.dataset_id] = item
            for index, spectrum in enumerate(spectra):
                title = report_text(spectrum.title)
                item = QTreeWidgetItem(self.spectra, [title])
                item.setData(0, Qt.ItemDataRole.UserRole, index)
                item.setToolTip(0, f"{title}\n{filename} · " + tr("Line {value}", value=spectrum.source_line))
            self.datasets.horizontalHeader().setVisible(self.datasets.rowCount() > 0)

    def _show_empty_report(self):
        self._dataset_id = None
        self._clear_population_view()
        self._select_ids(())
        self.log_model.set_table((), ())
        details = log_overview_status(self._report) + "\n" + tr("No displayable calculation results were found in this log.")
        self._show_inspector(self.log_table, tr("Calculation results"), details,
                             source_file_details((self._report.source,)))

    def _show_log_selection(self, kind, index):
        snapshot = self._log_snapshot
        if snapshot is None:
            self._clear_population_view()
            self._select_ids(())
            self.geometry_pane.hide()
        elif self.selected_snapshot is None or self.selected_snapshot.ref != snapshot.ref:
            self._show_snapshot_scene(snapshot)
        else:
            self.geometry_pane.show()
        self._dataset_id = None
        self._log_selection = kind, index
        self.design_button.setEnabled(snapshot is not None)
        if kind == "spectrum":
            data = self._report.spectra[index]
            self._preview_index = index
            self.spectrum_preview.set_spectrum(data)
            title, line = report_text(data.title), data.source_line
            self.log_model.set_table(data.columns, data.rows)
            explanation = spectrum_explanation(data)
            description = title + " · " + tr("{count} rows", count=len(data.rows))
            selected, other = self.spectra, self.datasets
            item = self.spectra.topLevelItem(index)
        else:
            series = self._series[index]
            prop = series[0]
            title, line = report_text(prop.label), prop.line
            self._load_property_table(series)
            explanation = property_explanation(prop)
            description = f"{tr(prop.group)} · {title}   {prop.value} {prop.unit}\n{report_text(prop.context)}".rstrip()
            selected, other = self.datasets, self.spectra
            item = self._series_items[index]
        with QSignalBlocker(selected), QSignalBlocker(other):
            if selected is self.spectra or self.datasets.name_item(self.datasets.currentItem()) != item:
                selected.setCurrentItem(item)
            other.clearSelection()
            other.setCurrentItem(None)
        details = "\n".join((description, tr("Source file  ") + log_filename(self._report),
                             tr("Source line  ") + str(line), log_overview_status(self._report)))
        self._show_inspector(self.log_table, title, details, source_file_details((self._report.source,)),
                             explanation=explanation)

    def _load_property_table(self, series):
        self.log_model.set_table(("Value", "Unit", "Calculation context", "Log line"),
                                 tuple((p.value, p.unit, report_text(p.context), p.line) for p in series),
                                 property_rows=True)

    def _show_inspector(self, table, title, details, evidence, *, explanation=""):
        self.tables.setCurrentWidget(table)
        self.table_title.setText(title)
        self.details.setText(details)
        self.evidence.setPlainText(evidence)
        self._set_result_explanation(explanation)

    def _set_result_explanation(self, text=""):
        self.explanation.setText(text)
        self.explanation_card.setVisible(bool(text))
        self._fit_result_table()

    def _fit_result_table(self):
        rows = self.log_model.rowCount()
        if (self.explanation_card.isHidden() or self.tables.currentWidget() is not self.log_table
                or not 0 < rows <= _COMPACT_DETAIL_ROWS):
            self.tables.setMaximumHeight(self._full_result_table_height)
            return
        height = self.log_table.horizontalHeader().sizeHint().height() + 2 * self.tables.frameWidth()
        height += sum(self.log_table.rowHeight(row) for row in range(rows))
        scrollbar = self.log_table.horizontalScrollBar()
        if scrollbar.maximum():
            height += scrollbar.sizeHint().height()
        self.tables.setMaximumHeight(height)
