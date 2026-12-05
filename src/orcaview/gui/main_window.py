"""Desktop entry point, window lifecycle and file menu actions."""

from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from threading import Event
import math
import os
import sys

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMainWindow, QMessageBox

from orcaview import __version__
from orcaview.appearance import AppearanceStore
from orcaview.application.document import MoleculeDocument
from orcaview.application.project import load_project, save_project
from orcaview.application.session import Session
from orcaview.application.structure_import import (
    OpenedTrajectory, PeriodicFile, open_file_filters, open_file_format, read_structure_file,
)
from orcaview.core.methods import ALL_JOBS
from orcaview.core.models import CalculationSpec
from orcaview.core.resource_defaults import detect_resources
from orcaview.gui import typography
from orcaview.gui.appearance_dialog import AppearanceDialog
from orcaview.gui.file_dialogs import document_directory, suggested_file
from orcaview.gui.file_drop import WorkspaceFileDrop
from orcaview.gui.language_settings import load_interface_language
from orcaview.gui.native_input import edit_native_input
from orcaview.gui.result_import import read_native_session, read_summary_view
from orcaview.gui.structure_image_dialog import StructureImageDialog
from orcaview.gui.update_dialog import UpdateDialog
from orcaview.gui.version_info import desktop_version_info
from orcaview.gui.workspace_columns import WorkspaceColumns
from orcaview.gui.workspace_transition import WorkspaceTransition
from orcaview.i18n import diagnostic_text, tr
from orcaview.io.xyz import parse_xyz
from orcaview.orca.log_input import native_continuation_input

from .window.calculation_controls import CalculationControls
from .window.calculation_form import create_calculation_dock
from .window.imports import FileImportActions
from .window.input_preview import InputPreviewActions
from .window.layout import (
    STYLE, create_actions, create_navigation_dock, create_preview_dock, create_status_bar,
    create_toolbars, create_workspace_tabs,
)
from .window.workspaces import WorkspaceNavigation


APP_ICON = Path(__file__).with_name("assets") / "orcaview.png"


def demo_benzene():
    """Geometry display only. Bond orders are unknown in XYZ files."""
    lines = ["12", "Benzene · demonstration geometry"]
    for element, radius in (("C", 1.397), ("H", 2.481)):
        for i in range(6):
            angle = math.pi * i / 3
            lines.append("{} {:.8f} {:.8f} 0.0".format(element, radius * math.cos(angle), radius * math.sin(angle)))
    return parse_xyz("\n".join(lines), name="Benzene")


class MainWindow(CalculationControls, InputPreviewActions, WorkspaceNavigation, FileImportActions, QMainWindow):
    closing = Signal()

    def __init__(self, *, appearance_store=None):
        super().__init__()
        self.appearance_store = AppearanceStore() if appearance_store is None else appearance_store
        self.resources = detect_resources()
        self.default_calculation = CalculationSpec()
        self.session = Session(molecule=demo_benzene(), calculation=replace(self.default_calculation, job_type="OPT"))
        self.dirty = False
        self._loading = True
        self._workspace_version = 0
        self._initialize_file_reader()
        self._update_dialog = None
        self._trajectory_dialog = None
        self.resize(1440, 980)
        self.setMinimumSize(1120, 780)
        self.setStyleSheet(typography.stylesheet(STYLE))
        versions = desktop_version_info()
        create_actions(self)
        create_toolbars(self, versions.platform_name, APP_ICON)
        create_workspace_tabs(self)
        create_navigation_dock(self)
        create_calculation_dock(self)
        create_preview_dock(self)
        self._structure_bottom_visible = True
        self._work_docks_hidden = False
        self._previous_page = self.input_page
        self.workspace_tabs.currentChanged.connect(self._workspace_changed)
        self.design_panel.geometry_changed.connect(self._design_geometry_changed)
        self.design_panel.new_requested.connect(self._new_design)
        self.foundation_panel.design_requested.connect(self._design_result)
        self.foundation_panel.frame_requested.connect(self._use_frame_for_task)
        self.foundation_panel.continue_input_requested.connect(self._continue_log_in_input)
        self.viewport.selection_changed.connect(self._selection_changed)
        for viewport in self._viewports:
            viewport.selection_changed.connect(self._update_structure_image_action)
        self.orbital_panel.viewport.surface_changed.connect(self._update_structure_image_action)
        self.workspace_tabs.currentChanged.connect(self._update_structure_image_action)
        create_status_bar(self, versions)
        self._load_controls()
        self.statusBar().showMessage(self.resource_hint.text(), 8000)
        self._update_structure_image_action()
        self.columns = WorkspaceColumns(self, self.tree_dock, self.inspector_dock)
        self.workspace_transition = WorkspaceTransition(
            self, self.workspace_tabs, (self.design_panel, self.orbital_panel),
            (self.tree_dock, self.inspector_dock, self.bottom_dock),
        )
        self.resizeDocks([self.bottom_dock], [260], Qt.Orientation.Vertical)
        self.file_drop = WorkspaceFileDrop(self, (self.tree_dock, self.inspector_dock, self.bottom_dock))

    def show_appearance_dialog(self):
        dialog = AppearanceDialog(self.appearance, self.appearance_store, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            settings = dialog.settings()
            try:
                self.appearance_store.save(settings)
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, tr("Molecular appearance"),
                                    tr("Could not save molecular appearance: {error}", error=diagnostic_text(exc)))
            else:
                self._apply_appearance(settings)
        dialog.deleteLater()

    def _apply_appearance(self, settings):
        self.appearance = settings
        colors = self.appearance_store.overrides(settings.palette_id)
        for viewport in self._viewports:
            viewport.set_appearance(settings, colors)
        self.foundation_panel.set_preview_appearance(settings, colors)
        if self._trajectory_dialog is not None:
            self._trajectory_dialog.preview.viewport.set_appearance(settings, colors)
        self.design_panel.canvas.set_element_colors(colors)

    def show_update_dialog(self):
        if self._update_dialog is None:
            self._update_dialog = UpdateDialog(self)
        if not self._update_dialog.isVisible():
            self._update_dialog.show()
            self._update_dialog.check()
        self._update_dialog.raise_()
        self._update_dialog.activateWindow()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "view_toolbar"):
            # Keep both sets of controls visible when translations need more room.
            required = self.file_toolbar.sizeHint().width() + self.view_toolbar.sizeHint().width()
            needs_break = event.size().width() < required
            if needs_break and not self.toolBarBreak(self.view_toolbar):
                self.insertToolBarBreak(self.view_toolbar)
            elif not needs_break and self.toolBarBreak(self.view_toolbar):
                self.removeToolBarBreak(self.view_toolbar)

    def export_structure_image(self):
        views = self._structure_image_views()
        if views:
            molecule = self._active_viewport().molecule or self.session.molecule
            dialog = StructureImageDialog(views, molecule.name, self)
            if dialog.exec():
                self.statusBar().showMessage(tr("Structure image saved to {path}", path=dialog.output_path), 8000)
            dialog.deleteLater()

    def _update_title(self):
        changed = self.dirty or self.input_preview.pending
        self.setWindowTitle("{}{} · OrcaView {}".format("* " if changed else "", self.session.molecule.name, __version__))

    def _error(self, exc):
        message = diagnostic_text(exc)
        self.log.appendPlainText(message)
        QMessageBox.warning(self, tr("Operation incomplete"), message)

    def _guard_discard(self):
        if not self.dirty and not self.input_preview.pending:
            return True
        choice = QMessageBox.question(self, tr("Unsaved settings"), tr("Save the current project first?"), QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        if choice == QMessageBox.StandardButton.Save:
            return self.save_project_dialog()
        return choice == QMessageBox.StandardButton.Discard

    def open_file(self):
        if not self.open_file_action.isEnabled():
            return
        filename, _ = QFileDialog.getOpenFileName(self, tr("Open file"), str(document_directory(self)),
                                                  open_file_filters(tr), tr("All files") + " (*)")
        if filename:
            self.open_file_path(Path(filename))

    open_xyz = open_file

    def open_file_path(self, path):
        if not self.open_file_action.isEnabled():
            return
        try:
            fmt = open_file_format(path)
            if fmt == "orcaview-project":
                self._open_project_path(str(path))
            elif fmt == "orca-output":
                self._start_read(path, read_native_session, log=True)
            elif fmt == "orca-gbw":
                self.open_gbw(path)
            elif fmt == "rdkit-json":
                self.open_rdkit(path)
            elif fmt == "xyz" and path.stat().st_size <= 64 * 1024:
                # Small XYZ files can be opened immediately without an external converter.
                result = read_structure_file(path)
                if isinstance(result, (PeriodicFile, OpenedTrajectory)) or self._guard_discard():
                    self._display_read_result(path, result)
            elif fmt in ("gaussian-cube", "xyz"):
                self._read_cancel = Event()
                self._start_read(path, read_structure_file, None, self._read_cancel)
            else:
                self._start_read(path, read_structure_file)
        except (ValueError, OSError) as exc:
            self._error(exc)

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Open project"), str(document_directory(self)),
                                              "OrcaView (*.oview.json);;JSON (*.json)")
        self._open_project_path(path)

    def _open_project_path(self, path):
        if not path or not self._guard_discard():
            return
        try:
            session = load_project(Path(path))
            if session.log_report is not None or (session.tracked_document is not None and session.document.records()[1]):
                self.open_result_session(session, mark_dirty=False, project_path=path)
            else:
                self.session = session
                self._load_controls(project_path=path)
                self.workspace_tabs.setCurrentWidget(self.input_page if session.molecule.atoms else self.design_panel)
            self.log.appendPlainText(tr("Project loaded: {}", path))
        except (ValueError, OSError) as exc:
            self._error(exc)

    def save_project_dialog(self):
        if self.session.molecule.atoms and not self._update_preview():
            self._error(ValueError(tr("Correct the calculation settings before saving the project.")))
            return False
        suggested = suggested_file(self, self.session.molecule.name, ".oview.json")
        path, _ = QFileDialog.getSaveFileName(self, tr("Save project"), suggested, "OrcaView (*.oview.json)")
        if not path:
            return False
        try:
            save_project(self.session, Path(path))
            self._set_structure_heading(path)
            self.foundation_panel.set_document(self.session.document, project_path=path)
            self.dirty = False
            self._update_title()
            self.log.appendPlainText(tr("Project saved: {}", path))
            return True
        except (ValueError, OSError) as exc:
            self._error(exc)
            return False

    def open_native_input_editor(self):
        if not self.session.molecule.atoms:
            return
        text = self._update_preview()
        edit_native_input(self, text or (self.input_preview.toPlainText() if self.input_preview.pending else ""))

    def import_native_output(self):
        if not self.import_action.isEnabled():
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Import ORCA results"), str(document_directory(self)),
                                              tr("ORCA output") + " (*.out *.log);;" + tr("All files") + " (*)")
        if path:
            self._start_read(Path(path), read_native_session, log=True)

    def open_output(self):
        if not self.summary_action.isEnabled():
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Read single-job output"), str(document_directory(self)),
                                              tr("ORCA output") + " (*.out *.log);;" + tr("All files") + " (*)")
        if not path:
            return
        job, accepted = QInputDialog.getItem(self, tr("Output job type"), tr("Select the original job type to assess convergence"), list(ALL_JOBS), 0, False)
        if not accepted:
            return
        self._start_read(Path(path), read_summary_view, job, log=True)

    def _edit_full_log_input(self):
        settings = self._log_settings
        if settings is None:
            return
        text = (native_continuation_input(settings, self.session.molecule, calculation=self.session.calculation)
                or native_continuation_input(settings, self.session.molecule))
        if text is None:
            self._error(ValueError(tr("The original coordinate syntax cannot be replaced with the current geometry.")))
            return
        edit_native_input(self, text)

    def _use_frame_for_task(self, selection):
        try:
            molecule, spec = self._frame_task_settings(selection)
            document = MoleculeDocument.from_molecule(molecule, selection.provenance,
                                                      source_unit=selection.record.source_unit)
        except ValueError as exc:
            self._error(exc)
            return
        app = QApplication.instance()
        windows = getattr(app, "_frame_task_windows", None)
        if windows is None:
            windows = app._frame_task_windows = set()
        window = MainWindow(appearance_store=self.appearance_store)
        windows.add(window)
        window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        window.closing.connect(lambda: windows.discard(window))
        window.session = Session.from_document(document, spec, "")
        window._load_controls()
        window.workspace_tabs.setCurrentWidget(window.input_page)
        window.dirty = True
        window._update_title()
        window.statusBar().showMessage(tr("Started a new task from the selected frame."), 8000)
        window.show()
        window.raise_()
        window.activateWindow()
        return window

    def closeEvent(self, event):
        if self._guard_discard():
            if self._update_dialog is not None:
                if not self._update_dialog.finish_on_exit():
                    event.ignore()
                    return
                self._update_dialog.reject()
            self.design_panel.discard_pending_job()
            self.orbital_panel.shutdown()
            if self._trajectory_dialog is not None:
                self._trajectory_dialog.close()
            self._cancel_read()
            self._reader.shutdown(wait=False, cancel_futures=True)
            self.closing.emit()
            event.accept()
        else:
            event.ignore()


def launch(screenshot=None, *, configure=None):
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("OrcaView")
    locale = load_interface_language(app)
    app.setWindowIcon(QIcon(str(APP_ICON)))
    app.setFont(typography.interface_font(locale))
    window = MainWindow()
    if configure is not None:
        configure(window)
    if screenshot is not None:
        from PySide6.QtCore import QIODevice, QSaveFile

        # A hidden widget can be laid out and painted without mapping a desktop window.
        target = window._trajectory_dialog or window
        target.ensurePolished()
        image = target.grab()
        output = QSaveFile(str(screenshot))
        image_format = Path(screenshot).suffix.lstrip(".").upper()
        if not output.open(QIODevice.OpenModeFlag.WriteOnly):
            raise OSError(output.errorString())
        if not image_format or not image.save(output, image_format):
            output.cancelWriting()
            raise ValueError("Could not encode the desktop screenshot using the filename extension")
        if not output.commit():
            raise OSError(output.errorString())
        return 0
    taskbar = nullcontext()
    if app.platformName() == "windows" and (launcher := os.environ.get("ORCAVIEW_PORTABLE_EXE")):
        from .windows_taskbar import portable_taskbar
        taskbar = portable_taskbar(window, launcher)
    with taskbar:
        window.show()
        if window._trajectory_dialog is not None:
            window._trajectory_dialog.raise_()
            window._trajectory_dialog.activateWindow()
        return app.exec()
