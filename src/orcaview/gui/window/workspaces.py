"""Coordinate geometry, selection and document state across desktop workspaces."""

from collections import Counter
from dataclasses import replace

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QMessageBox

from orcaview.i18n import diagnostic_text, tr
from orcaview.application.session import Session
from orcaview.application.structure_import import orbital_source
from orcaview.core.models import Atom, Molecule
from orcaview.gui.file_dialogs import set_document_directory
from orcaview.gui.foundation_demo import build_foundation_demo
from orcaview.gui.result_demo import build_result_demo
from orcaview.gui.result_display import display_file_name
from orcaview.gui.result_import import active_log_job


class WorkspaceNavigation:
    def _load_controls(self, *, project_path=None, opened_path=None):
        self._workspace_version += 1
        self._loading = True
        self.input_preview.pending = False
        job = active_log_job(self.session)
        self._log_settings = self.session.log_report.settings_for_job(job) if self.session.log_report else None
        self.method_form.setEnabled(True)
        self.block_options.setEnabled(True)
        self._load_calculation_controls()
        molecule = self.session.molecule
        self._refresh_input_geometry(molecule)
        self._set_structure_heading(project_path or self.session.source_path)
        if molecule.atoms:
            self.tree.set_structure(molecule.name)
        self.dirty = False
        self._loading = False
        self._update_preview()
        self.design_panel.set_document(self.session.document)
        self.foundation_panel.set_document(self.session.document, input_path=self.session.source_path,
                                           project_path=project_path)
        report_only = bool(job) or (self.session.log_report is not None and not molecule.atoms
                                    and self.session.document.head.parent is None)
        self.log_native_button.setVisible(bool(molecule.atoms and self._log_settings and self._log_settings.needs_native_input))
        self.log_native_button.setToolTip("\n".join(diagnostic_text(line) for line in self._log_settings.error.splitlines())
                                         if self._log_settings else "")
        self.foundation_panel.set_log_report(self.session.log_report, standalone=report_only,
                                             opened_path=opened_path or project_path)
        self._update_title()
        self._set_orbital_source(project_path)
        source = project_path or opened_path or self.session.source_path
        if source:
            set_document_directory(self, source)

    def _set_orbital_source(self, project_path):
        source = orbital_source(self.session)
        self.orbital_panel.set_source(source, self.session.molden_orbitals or self.session.cube_grid, project_path)

    def _orbital_availability_changed(self, available, detail):
        tabs, panel = self.workspace_tabs, self.orbital_panel
        index = tabs.indexOf(panel)
        if not available and tabs.currentWidget() is panel:
            tabs.setCurrentWidget(self.input_page if self.session.molecule.atoms else self.design_panel)
        tabs.setTabEnabled(index, available)
        tabs.setTabToolTip(index, panel.title.text() if available else
                           (detail or tr("Open a Molden wavefunction or a Cube file.")))
        if available and tabs.currentWidget() is panel:
            panel.activate()
        if detail and panel.future is None:
            self.log.appendPlainText(detail)
            self.statusBar().showMessage(detail, 8000)

    def _refresh_input_geometry(self, molecule, *, keep_view=False):
        has_atoms = bool(molecule.atoms)
        previous = self.viewport.molecule
        if previous is not None and has_atoms != bool(previous.atoms):
            page = self.workspace_tabs.currentWidget()
            if not has_atoms and page is self.input_page and not self._work_docks_hidden:
                self._structure_bottom_visible = not self.bottom_dock.isHidden()
            self._set_workspace_docks(page)
        self.heading.setVisible(has_atoms)
        self.viewport.setVisible(has_atoms)
        self.inspector_dock.widget().setEnabled(has_atoms)
        self.tabs.setEnabled(has_atoms)
        self.tree.setEnabled(has_atoms)
        has_view = has_atoms or self.workspace_tabs.currentWidget() is self.orbital_panel
        self.view_toolbar.setEnabled(has_view)
        self.fit_action.setEnabled(has_view)
        for action in (self.export_action, self.native_editor_action, self.labels_action, self.find_method_action):
            action.setEnabled(has_atoms)
        self.viewport.set_molecule(molecule, keep_view=keep_view)
        if not has_atoms:
            self.tree.clear()
            self.selection.clear()
            self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.subtitle.setText(tr("The current design has no atoms."))
            return
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        counts = Counter(a.element for a in molecule.atoms)
        formula = " ".join("{}{}".format(element, counts[element] if counts[element] > 1 else "") for element in sorted(counts))
        self.subtitle.setText(tr("{}  /  {} atoms  /  Coordinates in Å", formula, len(molecule.atoms)))

    def _new_design(self):
        if not self._guard_discard():
            return
        seed = Molecule(tr("New molecule"), (Atom("C", 0., 0., 0.),), bonds_explicit=True)
        self.session = Session(molecule=seed, calculation=replace(self.default_calculation, job_type="OPT"))
        self._load_controls()
        self.workspace_tabs.setCurrentWidget(self.design_panel)
        self.dirty = True
        self._update_title()

    def _design_geometry_changed(self):
        previous = self.viewport.molecule
        molecule = self.session.molecule
        if (previous.charge, previous.multiplicity) != (molecule.charge, molecule.multiplicity):
            for control, value in ((self.charge, molecule.charge), (self.multiplicity, molecule.multiplicity)):
                with QSignalBlocker(control):
                    control.setRange(min(control.minimum(), value), max(control.maximum(), value))
                    control.setValue(value)
        if molecule.atoms and (not previous.atoms or previous.name != molecule.name):
            self.tree.set_structure(molecule.name)
            self._set_structure_heading(self._structure_path)
        if previous != molecule:
            self._refresh_input_geometry(molecule, keep_view=True)
        # An edit can make previously rejected form values valid. Preview them
        # without publishing a second revision that would invalidate this undo.
        self._settings_changed(commit_settings=False)
        if self.foundation_panel.showing_independent_log:
            self.foundation_panel.set_log_report(self.session.log_report)

    def _design_result(self, ref):
        panel = self.foundation_panel
        context = panel.selection_context
        if (self.workspace_tabs.currentWidget() is not panel or panel.document is not self.session.document
                or context is None or context.geometry != ref):
            return
        try:
            self.design_panel.set_document(self.session.document)
            self.design_panel.use_result_geometry(ref)
        except ValueError as exc:
            self._error(exc)
            return
        self.workspace_tabs.setCurrentWidget(self.design_panel)

    def _set_structure_heading(self, path):
        self._structure_path = path
        name = display_file_name(path, self.session.molecule.name)
        self.heading.setText(name)
        self.heading.setToolTip(str(path or name))

    def _workspace_changed(self, index):
        page = self.workspace_tabs.widget(index)
        previous = self._previous_page
        self._previous_page = page
        if previous is self.input_page and not self._work_docks_hidden:
            self._structure_bottom_visible = not self.bottom_dock.isHidden()
        self._set_workspace_docks(page)
        has_view = bool(self.session.molecule.atoms) or page is self.orbital_panel
        self.view_toolbar.setEnabled(has_view)
        self.fit_action.setEnabled(has_view)
        if page is self.orbital_panel:
            page.activate()
            return
        if page is self.design_panel:
            self.design_panel.set_document(self.session.document)
            return
        showing_results = page is self.foundation_panel
        self.columns.set_results(showing_results)
        if not self.session.molecule.atoms:
            self.statusBar().clearMessage()
            if showing_results and self.foundation_panel.showing_independent_log:
                return
            if not self.isVisible():
                # Command-line startup and offscreen captures can choose an empty page explicitly.
                return
            choices = QMessageBox.StandardButton
            dialog = QMessageBox(QMessageBox.Icon.Question, tr("Empty molecule"),
                                 tr("The current design has no atoms. Return to Design to draw a molecule?"),
                                 choices.Yes | choices.No, self)
            dialog.button(choices.Yes).setText(tr("Yes"))
            dialog.button(choices.No).setText(tr("No"))
            dialog.setDefaultButton(choices.Yes)
            if dialog.exec() == choices.Yes:
                self.workspace_tabs.setCurrentWidget(self.design_panel)
            return
        if showing_results:
            self.foundation_panel.set_document(self.session.document)

    def _set_workspace_docks(self, page):
        hidden = page in (self.design_panel, self.orbital_panel) or not self.session.molecule.atoms
        self.bottom_dock.setVisible(not hidden and page is self.input_page and self._structure_bottom_visible)
        if hidden == self._work_docks_hidden:
            return
        self._work_docks_hidden = hidden
        sides = (self.tree_dock, self.inspector_dock)
        if hidden:
            self._design_side_visibility = tuple(not dock.isHidden() for dock in sides)
            for dock in sides:
                dock.hide()
        else:
            for dock, visible in zip(sides, self._design_side_visibility):
                dock.setVisible(visible)
            self.columns.apply()

    def _active_viewport(self):
        page = self.workspace_tabs.currentWidget()
        if page is self.design_panel:
            return self.design_panel.viewport
        if page is self.foundation_panel:
            return self.foundation_panel.viewport
        if page is self.orbital_panel:
            return self.orbital_panel.viewport
        return self.viewport

    def _fit_active_view(self):
        self._active_viewport().fit()

    def _structure_image_views(self):
        page = self.workspace_tabs.currentWidget()
        if page is self.foundation_panel and self.foundation_panel.geometry_pane.isHidden():
            return []
        if page is self.orbital_panel:
            surface = self.orbital_panel.viewport.surface
            if surface is None or not surface.faces:
                return []
        views = [(tr("3D view"), self._active_viewport())]
        if page is self.design_panel:
            views.insert(0, (tr("2D sketch"), self.design_panel.canvas))
            if page.left_views.currentWidget() is page.polymer_view:
                views.insert(0, (page.polymer_display.currentText(), page.polymer_view))
        return [(name, view) for name, view in views if view.has_exportable_structure() and not view.size().isEmpty()]

    def _update_structure_image_action(self):
        self.structure_image_action.setEnabled(bool(self._structure_image_views()))

    def open_result_session(self, session, dataset_id=None, *, mark_dirty=True, project_path=None, opened_path=None,
                            message=None, timeout_ms=8000, show_input=False):
        """Display a validated session after its caller has handled unsaved edits."""
        document = session.document
        datasets = document.records()[1]
        if dataset_id is not None:
            selected = document.dataset(dataset_id)
        elif session.log_report is not None:
            selected = next((d for d in datasets if "orca-final-single-point-energy" in d.quality), None)
        else:
            selected = next(iter(datasets), None)
        if selected is not None:
            selected.validate_geometry(document.resolve(selected.geometry))
        self.session = session
        self._load_controls(project_path=project_path, opened_path=opened_path)
        if session.molecule.atoms or self.foundation_panel.showing_independent_log:
            self.workspace_tabs.setCurrentWidget(self.input_page if show_input else self.foundation_panel)
            if selected is not None:
                self.foundation_panel.view_dataset(selected.dataset_id)
            if show_input:
                self.tabs.setCurrentWidget(self.input_preview)
            if self.foundation_panel.showing_independent_log and message is None:
                self.statusBar().clearMessage()
            else:
                self.statusBar().showMessage(message if message is not None else tr("Atoms are ordered by number. Select a row to locate its atom in the structure."), timeout_ms)
        else:
            self.workspace_tabs.setCurrentWidget(self.design_panel)
            self.statusBar().clearMessage()
        self.dirty = mark_dirty
        self._update_title()

    def load_analysis_demo(self):
        if self._guard_discard():
            session, dataset_id = build_result_demo()
            session.calculation = self.default_calculation
            self.open_result_session(session, dataset_id, message=tr("Loaded M6 synthetic charge example"))

    def load_foundation_demo(self):
        if not self._guard_discard():
            return
        session = build_foundation_demo()
        session.calculation = self.default_calculation
        charge = next(data for data in session.document.records()[1] if data.kind == "atomic_charge")
        self.open_result_session(session, charge.dataset_id, message=tr("M1 synthetic atomic charge example loaded"))
        self.log.appendPlainText(tr("Loaded M1 synthetic atomic charges with one missing value."))

    def _selection_changed(self, selected):
        atoms = self.session.molecule.atoms
        if not selected:
            self.selection.setText(tr("Select an atom to view its coordinates"))
            return
        lines = []
        for index in selected:
            a = atoms[index]
            lines.append("{}{}  ({:.4f}, {:.4f}, {:.4f}) Å".format(a.element, index + 1, a.x, a.y, a.z))
        self.selection.setText("\n".join(lines))

    def _toggle_labels(self, enabled):
        for viewport in self._viewports:
            viewport.labels = enabled
            viewport.update()
