"""Build and synchronize the calculation inspector and its method-dependent options."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QComboBox, QCompleter, QInputDialog, QMessageBox

from orcaview.core.integrals import (
    auxiliary_options, basis_options, grid_options, integral_options, scalar_options,
)
from orcaview.core.methods import (
    ACTIVE_SPACE_METHODS, EXCITED_STATE_METHODS, FREQUENCY_JOBS, METHODS, METHOD_GROUPS,
    REFERENCE_FUNCTIONAL_METHODS, canonical_method, dispersion_options, frozen_core_options,
    inherited_opt_convergence, method_spelling, opt_convergence_options, pno_options, reference_options,
)
from orcaview.core.solvation import (
    MODEL_LABELS, SOLVENTS, SOLVENT_LABELS, solvation_options, uses_numerical_frequencies,
)
from orcaview.i18n import tr


class CalculationControls:
    def _set_family_methods(self, family, method=None):
        self._fill_options(self.method, METHOD_GROUPS[family], method or "B3LYP", label=method_spelling)

    @staticmethod
    def _fill_options(control, choices, selected, *, optional=False, label=str):
        with QSignalBlocker(control):
            control.clear()
            if optional:
                control.addItem(tr("Automatic"), None)
            for value in choices:
                control.addItem(tr("Automatic") if value == "Auto" else label(value), value)
            index = control.findData(selected)
            if index >= 0:
                control.setCurrentIndex(index)

    def _set_auto_option(self, name, choices, spec):
        control = getattr(self, name)
        selected = control.currentData() if spec is None else getattr(spec, name)
        self._fill_options(control, choices, selected or "Auto")
        self.method_form.setRowVisible(control, len(choices) > 1)

    def _refresh_basis_options(self, spec=None):
        method = self.method.currentData()
        basis = self.basis.currentData()
        approximation = self.integral_approximation.currentData()
        self._set_auto_option("relativity", scalar_options(method, basis), spec)
        self._set_auto_option("integration_grid", grid_options(method, approximation), spec)
        if spec is not None:
            self._refresh_auxiliary_controls(spec)

    def _refresh_auxiliary_controls(self, spec):
        choices = auxiliary_options(spec.method, spec.basis, spec.integral_approximation, spec.block_options)
        for name, control in self.auxiliary_bases.items():
            self._fill_options(control, choices.get(name, ()), getattr(spec, name), optional=True)
            self.method_form.setRowVisible(control, name in choices)

    def _basis_or_approximation_changed(self):
        self._refresh_basis_options()
        self._settings_changed()

    def _fill_solvents(self, selected, *, custom=False):
        choices = SOLVENTS.get(self.solvation_model.currentData(), ())
        self._fill_options(self.solvent, choices, selected.lower() if selected else "water",
                           label=SOLVENT_LABELS.__getitem__)
        if self.solvation_model.currentData() == "DDCOSMO":
            with QSignalBlocker(self.solvent):
                self.solvent.addItem(tr("Custom dielectric constant (%xtb EPSILON)"), None)
                if custom:
                    self.solvent.setCurrentIndex(self.solvent.count() - 1)
        self.method_form.setRowVisible(self.solvent, bool(choices))

    def _solvation_changed(self):
        self._fill_solvents(self.solvent.currentData())
        self._settings_changed()

    def _set_job_options(self, spec=None):
        method = self.method.currentData()
        job = self.job.currentData()
        selected = spec.opt_convergence if spec else self.opt_convergence.currentData()
        levels = opt_convergence_options(job)
        selected = inherited_opt_convergence(selected, job)
        # Offer the manual presets and show a combined spelling when it was typed.
        self._fill_options(self.opt_convergence, [v for v in levels if " " not in v or v == selected], selected)
        self.method_form.setRowVisible(self.opt_convergence, len(levels) > 1)
        self._set_auto_option("wavefunction", reference_options(method, job), spec)
        models = solvation_options(method, job)
        selected = spec.solvation_model if spec else self.solvation_model.currentData()
        custom = ((spec.solvation_model == "DDCOSMO" and spec.solvent is None) if spec else
                  self.solvation_model.currentData() == "DDCOSMO" and self.solvent.currentData() is None)
        self._fill_options(self.solvation_model, models, selected, label=MODEL_LABELS.__getitem__)
        self.solvation_model.setItemText(0, tr("Gas phase"))
        self.method_form.setRowVisible(self.solvation_model, len(models) > 1)
        self._fill_solvents(spec.solvent if spec else self.solvent.currentData(), custom=custom)
        self._set_auto_option("integral_approximation", integral_options(method, job), spec)
        self._refresh_basis_options(spec)

    def _job_changed(self):
        previous = self.integral_approximation.currentText()
        self._set_job_options()
        if previous != self.integral_approximation.currentText():
            self.statusBar().showMessage(tr("Integral approximation for {job} changed to {approximation}.", job=self.job.currentText(), approximation=self.integral_approximation.currentText()), 7000)
        self._settings_changed()

    def _set_method_options(self, job_type, basis, spec=None):
        method = self.method.currentData()
        preset = METHODS[method]
        self.method_form.setRowVisible(self.active_electrons, method in ACTIVE_SPACE_METHODS)
        self.method_form.setRowVisible(self.active_orbitals, method in ACTIVE_SPACE_METHODS)
        self.method_form.setRowVisible(self.nroots, method in EXCITED_STATE_METHODS)
        self.method_form.setRowVisible(self.reference_functional, method in REFERENCE_FUNCTIONAL_METHODS)
        if preset.uses_orbital_basis:
            bases = basis_options(method)
            selected_basis = basis if basis in bases else "def2-SVP"
            self._fill_options(self.basis, bases, selected_basis)
        else:
            with QSignalBlocker(self.basis):
                self.basis.clear()
                self.basis.addItem(tr("Built in / fixed by method"), basis)
        self.basis.setEnabled(preset.uses_orbital_basis)
        self._set_auto_option("frozen_core", frozen_core_options(method), spec)
        self._set_auto_option("pno_preset", pno_options(method), spec)
        self._set_auto_option("dispersion", dispersion_options(method), spec)
        job_labels = {
            "SP": tr("Single-point energy  ·  SP"), "OPT": tr("Geometry optimization  ·  Opt"),
            "FREQ": tr("Frequencies"), "OPT_FREQ": tr("Optimization + frequencies"),
            "OPT_TS": tr("Transition state optimization · OptTS"), "OPT_TS_FREQ": tr("OptTS + frequencies"),
            "IRC": tr("Intrinsic reaction coordinate · IRC"),
        }
        with QSignalBlocker(self.job):
            self.job.clear()
            for key in preset.job_types:
                self.job.addItem(job_labels[key], key)
            if job_type in preset.job_types:
                self.job.setCurrentIndex(self.job.findData(job_type))
            self.job.setEnabled(len(preset.job_types) > 1)
        self._set_job_options(spec)

    def _method_group_changed(self):
        self._set_family_methods(self.method_group.currentData())
        self._method_changed()

    def find_method(self):
        if not self.session.molecule.atoms:
            return
        dialog = QInputDialog(self)
        dialog.setWindowTitle(tr("Find method"))
        dialog.setLabelText(tr("Method name or alias"))
        dialog.setComboBoxItems([method_spelling(name) for name in METHODS])
        dialog.setComboBoxEditable(True)
        dialog.setOkButtonText(tr("Selection"))
        dialog.setCancelButtonText(tr("Cancel"))
        combo = dialog.findChild(QComboBox)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        combo.setCurrentIndex(-1)
        completer = combo.completer()
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        dialog.resize(420, dialog.sizeHint().height())
        accepted = dialog.exec()
        query = dialog.textValue().strip()
        dialog.deleteLater()
        if not accepted:
            return
        try:
            method = canonical_method(query)
        except ValueError:
            QMessageBox.warning(self, tr("Method not found"), tr("No match for “{query}” in the method catalog.", query=query))
            return
        self.workspace_tabs.setCurrentWidget(self.input_page)
        self.inspector_dock.show()
        if method != self.method.currentData():
            family = METHODS[method].family
            with QSignalBlocker(self.method_group):
                self.method_group.setCurrentIndex(self.method_group.findData(family))
            self._set_family_methods(family, method)
            self._method_changed()
        self.inspector_dock.widget().ensureWidgetVisible(self.method)

    def _method_changed(self):
        previous_job = self.job.currentData()
        previous_basis = self.basis.currentText()
        self._set_method_options(previous_job, self.basis.currentData())
        changes = []
        if previous_job != self.job.currentData():
            changes.append(tr("Job type changed to {job}", job=self.job.currentText()))
        if previous_basis != self.basis.currentText():
            changes.append(tr("Orbital basis set changed to {basis}", basis=self.basis.currentText()))
        if changes:
            self.statusBar().showMessage(f"{self.method.currentText()} · " + ", ".join(changes), 7000)
        self._settings_changed()

    def _load_calculation_controls(self, *, keep_expanded=False):
        molecule, spec = self.session.molecule, self.session.calculation
        family = METHODS[spec.method].family
        with QSignalBlocker(self.method_group):
            self.method_group.setCurrentIndex(self.method_group.findData(family))
        self._set_family_methods(family, spec.method)
        self._set_method_options(spec.job_type, spec.basis, spec)
        self.active_electrons.setValue(spec.active_electrons or 0)
        self.active_orbitals.setValue(spec.active_orbitals or 0)
        self.nroots.setValue(spec.nroots or 5)
        reference = self.reference_functional.findData(spec.reference_functional or "B3LYP")
        self.reference_functional.setCurrentIndex(reference)
        self.electron_channel.setCurrentIndex(max(0, self.electron_channel.findData(spec.electron_channel)))
        for control, value in [(self.charge, molecule.charge), (self.multiplicity, molecule.multiplicity),
                               (self.cores, spec.cores), (self.maxcore, spec.maxcore_mb)]:
            # Expand the controls to retain values from previously saved projects.
            control.setRange(min(control.minimum(), value), max(control.maximum(), value))
            control.setValue(value)
        self.scf_convergence.setCurrentIndex(self.scf_convergence.findData(spec.scf_convergence))
        self.block_options.load(spec, keep_expanded=keep_expanded)

    def _update_frequency_labels(self, spec):
        numerical = uses_numerical_frequencies(spec)
        for job, label in (
            ("FREQ", tr("Numerical frequencies  ·  NumFreq") if numerical else tr("Analytical frequencies  ·  Freq")),
            ("OPT_FREQ", tr("Optimization + numerical frequencies") if numerical else tr("Optimization + frequencies")),
            ("OPT_TS_FREQ", tr("OptTS + numerical frequencies") if numerical else tr("OptTS + frequencies")),
        ):
            index = self.job.findData(job)
            if index >= 0:
                self.job.setItemText(index, label)
        self.method_form.setRowVisible(self.method_hint, numerical and spec.job_type in FREQUENCY_JOBS)
