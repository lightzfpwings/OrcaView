"""Validate and apply calculation settings, editable input and exported input."""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QFileDialog

from orcaview.i18n import diagnostic_text, tr
from orcaview.core.methods import (
    ACTIVE_SPACE_METHODS, ELECTRON_CHANNEL_METHODS, EXCITED_STATE_METHODS, FREQUENCY_JOBS,
    REFERENCE_FUNCTIONAL_METHODS,
)
from orcaview.core.models import CalculationSpec
from orcaview.gui.file_dialogs import suggested_file
from orcaview.orca.input import render_input
from orcaview.orca.log_input import native_continuation_input


class InputPreviewActions:
    def _settings_changed(self, *args, commit_settings=True):
        if self._loading:
            return
        self._workspace_version += 1
        self.dirty = True
        self._update_title()
        self._update_preview(commit_settings=commit_settings)
        self.foundation_panel.set_document(self.session.document)

    def _preview_edited(self):
        if self.input_preview.pending:
            self._workspace_version += 1
            self._update_title()

    def _commit_preview_edit(self):
        editor = self.input_preview
        if not editor.pending:
            return True
        before = self.session.document.head
        selection = [before.atom_ids[i] for i in self.viewport.selected if i < len(before.atom_ids)]
        previous_spec = self.session.calculation
        try:
            self.session.apply_input_preview(editor.toPlainText(), expected=editor.base_ref)
        except ValueError as exc:
            message = tr("Input edits have not been applied. {reason} · Escape discards this edit.",
                         reason=diagnostic_text(exc))
            self.validation.setText(message)
            self.validation.setToolTip(message)
            self.validation.setStyleSheet("color: #944A25; padding: 8px 0;")
            self.statusBar().showMessage(message)
            self.export_button.setEnabled(False)
            self.method_form.setEnabled(False)
            self.block_options.setEnabled(False)
            return False
        editor.pending = False
        self.method_form.setEnabled(True)
        self.block_options.setEnabled(True)
        self.statusBar().clearMessage()
        head = self.session.document.head
        changed = previous_spec != self.session.calculation or before is not head
        if changed or not self.export_button.isEnabled():
            self._loading = True
            try:
                self._load_calculation_controls(keep_expanded=True)
                if before is not head:
                    self._refresh_input_geometry(head.molecule, keep_view=True)
                    if selection:
                        rows = {atom_id: i for i, atom_id in enumerate(head.atom_ids)}
                        self.viewport.selected = [rows[key] for key in selection if key in rows]
                        self.viewport.selection_changed.emit(self.viewport.selected)
                    self.design_panel.set_document(self.session.document)
                    self.foundation_panel.set_document(self.session.document)
            finally:
                self._loading = False
            self.dirty |= changed
        self._update_preview(commit_settings=False)
        self._update_title()
        return True

    def _revert_preview_edit(self):
        self.input_preview.pending = False
        self.method_form.setEnabled(True)
        self.block_options.setEnabled(True)
        self.statusBar().clearMessage()
        self._update_preview()
        self._update_title()

    def _calculation_from_controls(self, method, job_type):
        active = method in ACTIVE_SPACE_METHODS
        excited = method in EXCITED_STATE_METHODS
        return CalculationSpec(
            method=method, basis=self.basis.currentData(), job_type=job_type,
            opt_convergence=self.opt_convergence.currentData(),
            numerical_frequency=self.session.calculation.numerical_frequency and job_type in FREQUENCY_JOBS,
            cores=self.cores.value(), maxcore_mb=self.maxcore.value(),
            scf_convergence=self.scf_convergence.currentData(), input_comments=self.session.calculation.input_comments,
            integral_approximation=self.integral_approximation.currentData() or "Auto",
            pno_preset=self.pno_preset.currentData() or "Auto",
            dispersion=self.dispersion.currentData() or "Auto",
            integration_grid=self.integration_grid.currentData() or "Auto",
            relativity=self.relativity.currentData() or "Auto",
            wavefunction=self.wavefunction.currentData() or "Auto",
            frozen_core=self.frozen_core.currentData() or "Auto",
            electron_channel=self.electron_channel.currentData(),
            solvation_model=self.solvation_model.currentData() or "Gas", solvent=self.solvent.currentData(),
            active_electrons=(self.active_electrons.value() or None) if active else None,
            active_orbitals=(self.active_orbitals.value() or None) if active else None,
            nroots=self.nroots.value() if excited else None,
            reference_functional=self.reference_functional.currentData() if method in REFERENCE_FUNCTIONAL_METHODS else None,
            block_options=tuple(item for item in self.session.calculation.block_options
                                if self.session.calculation.method == method and item.block == "freq"
                                and (item.block, item.key) in self.block_options.drafts),
            **{name: control.currentData() for name, control in self.auxiliary_bases.items()},
        )

    def _update_preview(self, *, commit_settings=True) -> str:
        """Return the validated input shown in the preview, or an empty string on failure."""
        if self.input_preview.pending:
            return self.input_preview.toPlainText() if self._commit_preview_edit() else ""
        cores, memory = self.cores.value(), self.maxcore.value()
        self.memory_hint.setText(tr("Configured total: {total:,} MB", total=cores * memory))
        if not self.session.molecule.atoms:
            self.input_preview.display("", self.session.document.head.ref, editable=False)
            self.validation.clear()
            self.validation.setToolTip("")
            self.export_button.setEnabled(False)
            return ""
        method = self.method.currentData()
        job_type = self.job.currentData()
        has_channel = method in ELECTRON_CHANNEL_METHODS and self.multiplicity.value() > 1
        self.method_form.setRowVisible(self.electron_channel, has_channel)
        if not has_channel:
            with QSignalBlocker(self.electron_channel):
                self.electron_channel.setCurrentIndex(0)
        try:
            spec = self._calculation_from_controls(method, job_type)
            self._update_frequency_labels(spec)
            removed = self.block_options.set_context(spec)
            if removed:
                names = ", ".join(f"%{block} {key}" for block, key in removed)
                message = tr("Removed settings incompatible with this calculation: {names}", names=names)
                self.log.appendPlainText(message)
                self.statusBar().showMessage(message, 10000)
            spec = replace(spec, block_options=self.block_options.overrides())
            has_scf_preset = ("scf", "Convergence") in self.block_options.options
            self.method_form.setRowVisible(self.scf_convergence, has_scf_preset)
            if not has_scf_preset and spec.scf_convergence != "Auto":
                with QSignalBlocker(self.scf_convergence):
                    self.scf_convergence.setCurrentIndex(0)
                spec = replace(spec, scf_convergence="Auto")
            self._refresh_auxiliary_controls(spec)
            spec = replace(spec, **{name: control.currentData() for name, control in self.auxiliary_bases.items()})
            charge, multiplicity = self.charge.value(), self.multiplicity.value()
            if commit_settings:
                document = self.session.tracked_document
                previous_head = document.head if document is not None else None
                text = self.session.apply_settings(spec, charge, multiplicity)
                if document is not None and document.head is not previous_head:
                    self.design_panel.set_document(document)
                    self.foundation_panel.set_document(document)
            else:
                molecule = replace(self.session.molecule, charge=charge, multiplicity=multiplicity)
                text = render_input(molecule, spec)
            if spec.peak_maxcore_per_process != spec.maxcore_mb:
                peak = spec.peak_maxcore_per_process
                self.memory_hint.setText(tr("Highest configured module budget: {peak:,} MB per process, {total:,} MB total",
                                            peak=peak, total=peak * cores))
            hint = self.validation.reserve_text
            native_text = None
            if self._log_settings is not None and self._log_settings.needs_native_input:
                molecule = replace(self.session.molecule, charge=charge, multiplicity=multiplicity)
                native_text = native_continuation_input(self._log_settings, molecule, calculation=spec)
                if native_text is not None:
                    text = native_text
                    hint = tr("Full log input is ready to export. Use “Edit full log input” to edit its native directives.")
                else:
                    hint = tr("The preview uses the form settings. The original directives are available in “Edit full log input”.")
            self.input_preview.display(text, self.session.document.head.ref, editable=native_text is None)
            self.input_preview.setToolTip(hint if native_text is not None else tr(
                "Edit the input here. Move the pointer outside or press Tab to apply. Escape discards the pending edit."))
            self.validation.setText(hint)
            self.validation.setToolTip(self.validation.text())
            self.validation.setStyleSheet("color: #466446; padding: 8px 0;")
            self.export_button.setEnabled(True)
            return text
        except ValueError as exc:
            message = diagnostic_text(exc)
            self.input_preview.display(tr("Input cannot be exported yet:\n{}", message), self.session.document.head.ref)
            self.validation.setText("● " + " ".join(message.splitlines()))
            self.validation.setToolTip(message)
            self.validation.setStyleSheet("color: #944A25; padding: 8px 0;")
            self.export_button.setEnabled(False)
            return ""

    def export_input(self):
        if not self.session.molecule.atoms:
            return
        text = self._update_preview()
        if not text:
            self._error(ValueError(tr("Correct the calculation settings before exporting input.")))
            return
        suggested = suggested_file(self, self.session.molecule.name, ".inp")
        path, _ = QFileDialog.getSaveFileName(self, tr("Export ORCA input"), suggested, tr("ORCA input") + " (*.inp)")
        if path:
            try:
                Path(path).write_text(text, encoding="utf-8")
                self.log.appendPlainText(tr("ORCA input exported: {}", path))
                self.statusBar().showMessage(tr("Input exported: {}", path), 8000)
            except (ValueError, OSError) as exc:
                self._error(exc)
