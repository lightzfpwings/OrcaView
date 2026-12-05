"""Run cancellable file reads and present imported structures, results and trajectories."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from orcaview.i18n import diagnostic_text, tr
from orcaview.application.archive_import import open_archive_coordinates
from orcaview.application.result_frames import frame_task_parameters
from orcaview.application.session import Session
from orcaview.application.structure_import import (
    OpenedStructure, OpenedTrajectory, PeriodicFile, PreparedMolden, PreparedRDKit, open_file_format,
    prepare_gbw_open, prepare_rdkit_open, read_structure_file,
)
from orcaview.gui.gbw_dialog import GbwOpenDialog
from orcaview.gui.result_display import report_text
from orcaview.gui.result_import import LogJobChoices, SummaryView, active_log_job, read_log_for_input
from orcaview.gui.trajectory_dialog import TrajectoryDialog
from orcaview.orca.preview import parse_preview
from orcaview.orca.log_progress import LogReadProgress
from orcaview.results import OrcaImportError


class FileImportActions:
    def _initialize_file_reader(self):
        self._reader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="orcaview-import")
        self._read_future = None
        self._read_show_input = False
        self._after_open = None
        self._read_cancel = None
        self._log_progress = None
        self._pending_result = None
        self._read_timer = QTimer(self)
        self._read_timer.setInterval(50)
        self._read_timer.timeout.connect(self._finish_read)

    def open_gbw(self, path, after_open=None):
        dialog = GbwOpenDialog(path, self)
        if dialog.exec():
            if dialog.choice == "existing":
                self._start_read(dialog.destination, read_structure_file, after_open=after_open)
            elif dialog.choice == "convert":
                self._read_cancel = Event()
                self._start_read(path, prepare_gbw_open, dialog.converter, dialog.expected, self._read_cancel,
                                 after_open=after_open)
                self.statusBar().showMessage(tr("Converting {path.name} to Molden…", path=path))
        dialog.deleteLater()

    def open_rdkit(self, path, after_open=None):
        if self.open_file_action.isEnabled():
            self._start_read(path, prepare_rdkit_open, after_open=after_open)

    def _select_rdkit_record(self, path, prepared, after_open):
        from orcaview.gui.rdkit_open_dialog import RDKitOpenDialog

        dialog = RDKitOpenDialog(path.name, prepared.record_names, self)
        if dialog.exec():
            number, optimize = dialog.options
            self._read_cancel = Event()
            cancel = self._read_cancel

            def read_selected(_path):
                return prepared.select(number, optimize_3d=optimize, cancel=cancel)

            self._start_read(path, read_selected, after_open=after_open)
        dialog.deleteLater()

    def open_pdb_archive(self):
        from orcaview.gui.pdb_archive_dialog import PdbArchiveDialog

        if not self.open_file_action.isEnabled():
            return
        dialog = PdbArchiveDialog(self)
        if dialog.exec() and dialog.open_path is not None:
            self._start_read(dialog.open_path, open_archive_coordinates, dialog.open_source,
                             after_open=lambda: self.workspace_tabs.setCurrentWidget(self.design_panel))
        dialog.deleteLater()

    def _show_native_result(self, path, session, *, show_input=False, mark_dirty=True):
        self.open_result_session(session, opened_path=path, show_input=show_input, mark_dirty=mark_dirty,
                                 message=tr("Imported structure and results from {path.name}. The project can now be saved.", path=path))
        self.log.appendPlainText(tr("Imported results from {path} into a separate project.", path=path))
        settings = self._log_settings
        if settings is None:
            message = tr("Geometry loaded. The log has no unambiguous input settings for this structure.")
        elif settings.calculation is None:
            message = tr("Geometry loaded. The form uses defaults. Edit the full log input to keep the original calculation.")
        elif settings.needs_native_input:
            message = tr("Matched settings are in Input. Review the full log input for any remaining settings.")
        else:
            message = tr("Loaded calculation settings from the ORCA log.")
        self.log.appendPlainText(message)
        if settings is not None and settings.error:
            self.log.appendPlainText("\n".join(diagnostic_text(line) for line in settings.error.splitlines()))
        self.statusBar().showMessage(message, 10000)

    def _show_summary(self, path, result):
        report = result.report
        show_report = report.properties or report.spectra or report.irc_paths or report.neb_paths or report.input_settings
        if not self.session.molecule.atoms:
            if show_report:
                self._show_log_only(path, result.report)
            else:
                self.workspace_tabs.setCurrentWidget(self.input_page)
            return
        self.output_summary.setPlainText(result.text)
        self.tabs.setCurrentWidget(self.output_summary)
        if show_report:
            self._show_log_only(path, result.report)
        else:
            self.workspace_tabs.setCurrentWidget(self.input_page)
        self.log.appendPlainText(tr("Output summary loaded: {path}", path=path))
        self.statusBar().showMessage(tr("Read summary from {path.name}", path=path), 8000)

    def _show_log_only(self, path, report):
        self.foundation_panel.set_log_report(report, standalone=True, opened_path=path)
        self.workspace_tabs.setCurrentWidget(self.foundation_panel)
        if not self.session.molecule.atoms:
            return
        self.statusBar().showMessage(tr("Viewing separate log {path.name}. The current project is retained.", path=path), 8000)

    def _continue_log_in_input(self):
        report = self.foundation_panel.log_report
        if report is None or not self.open_file_action.isEnabled():
            return
        if report is self.session.log_report and self.session.molecule.atoms:
            self.workspace_tabs.setCurrentWidget(self.input_page)
            self.tabs.setCurrentWidget(self.input_preview)
        elif report.source.path_hint:
            self._start_read(Path(report.source.path_hint), read_log_for_input, None, report.source.sha256, log=True,
                             show_input=True)

    def _choose_log_job(self, path, choices, *, mark_dirty=True):
        jobs = choices.jobs
        if len(jobs) > 1:
            labels = [report_text(job.settings.job) for job in jobs]
            selected, ok = QInputDialog.getItem(self, tr("Continue in Input"), tr("Choose the job to continue"),
                                                labels, len(labels) - 1, False)
            if not ok:
                self._show_log_only(path, choices.report)
                return False
            job = jobs[labels.index(selected)]
        else:
            job, = jobs
        self._show_native_result(path, job.session(choices.report), show_input=True, mark_dirty=mark_dirty)
        return True

    def _frame_task_settings(self, selection):
        current = self.session.molecule
        report = self.foundation_panel.log_report
        from_log = report is not None and report.source in selection.provenance.parents
        settings = report.settings_for_job(selection.job) if from_log else None
        separate_log = from_log and (self.session.log_report is not report or not current.atoms
                                     or active_log_job(self.session) != selection.job)
        if separate_log:
            return frame_task_parameters(selection, settings=settings)
        spec = self.session.calculation
        if self.input_preview.pending:
            current, _, spec, _ = parse_preview(self.input_preview.toPlainText(), current, spec)
        return frame_task_parameters(selection, current=current, calculation=spec, settings=settings)

    def _show_trajectory(self, path, result):
        if self._trajectory_dialog is not None:
            self._trajectory_dialog.close()
            self._trajectory_dialog.deleteLater()
        dialog = self._trajectory_dialog = TrajectoryDialog(path, result.frames, self, source=result.source)
        dialog.frame_requested.connect(self._use_frame_for_task)
        dialog.preview.viewport.set_appearance(self.appearance, self.appearance_store.overrides(self.appearance.palette_id))
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        return dialog

    def _read_context(self):
        return self._workspace_version, self.session.document.records()

    def _start_read(self, path, reader, *args, after_open=None, show_input=False, log=False):
        self._read_origin = self._read_context()
        self._read_show_input = show_input
        self._after_open = after_open
        self._read_path = path
        self.open_file_action.setEnabled(False)
        self.import_action.setEnabled(False)
        self.summary_action.setEnabled(False)
        self.cancel_read_button.setText(tr("Cancel opening"))
        self.cancel_read_button.show()
        self.statusBar().showMessage(tr("Reading {path.name}…", path=path))
        if log:
            self._log_progress = LogReadProgress()
            self._read_cancel = self._log_progress.cancelled
            self._read_stage = None
            self._show_read_progress()
            self.read_progress_bar.show()
            self._read_future = self._reader.submit(reader, path, *args, progress=self._log_progress)
        else:
            self._read_future = self._reader.submit(reader, path, *args)
        self._read_timer.start()

    def _show_read_progress(self):
        stage, percent = self._log_progress.state
        self.read_progress_bar.setValue(percent)
        if stage != self._read_stage:
            self._read_stage = stage
            self.statusBar().showMessage(tr("{stage} · {name}", stage=tr(stage), name=self._read_path.name))

    def _finish_read(self):
        future = self._read_future
        if future is None or not future.done():
            if self._log_progress is not None:
                self._show_read_progress()
            return
        self._read_timer.stop()
        self.read_progress_bar.hide()
        self._read_future = None
        path = self._read_path
        try:
            result = future.result()
            if self._read_origin != self._read_context() or QApplication.activeModalWidget() is not None:
                self._pending_result = (path, result)
                self.pending_result_button.setToolTip(str(path))
                self.pending_result_button.show()
                self.cancel_read_button.setText(tr("Discard open request"))
                self.statusBar().showMessage(tr("{path.name} is ready to open once the current operation is complete.", path=path))
            else:
                if isinstance(result, (Session, OpenedStructure, PreparedMolden, LogJobChoices)) and not self._guard_discard():
                    if isinstance(result, PreparedMolden):
                        result.folder.cleanup()
                    self._reset_reader()
                else:
                    self._display_read_result(path, result)
        except Exception as exc:
            self._reset_reader()
            if isinstance(exc, OrcaImportError):
                details = "\n".join(
                    f"{issue.code} · " + (tr("Line {issue.line} · ", issue=issue) if issue.line else "") + diagnostic_text(issue.message)
                    for issue in exc.issues
                )
            else:
                details = diagnostic_text(exc)
            self.statusBar().showMessage(tr("Could not read {path.name}", path=path), 8000)
            self._error(ValueError(f"{path.name}\n{details}"))

    def _open_pending_result(self):
        if self._pending_result is None:
            return
        path, result = self._pending_result
        if isinstance(result, (Session, OpenedStructure, PreparedMolden, LogJobChoices)) and not self._guard_discard():
            return
        self._display_read_result(path, result)

    def _display_read_result(self, path, result):
        after_open = self._after_open
        show_input = self._read_show_input
        self._reset_reader()
        if isinstance(result, PreparedRDKit):
            self._select_rdkit_record(path, result, after_open)
            return
        if isinstance(result, PreparedMolden):
            path = result.destination
            try:
                result = result.publish()
            except (ValueError, OSError) as exc:
                self._error(exc)
                return
        if isinstance(result, PeriodicFile):
            dialog = QMessageBox(QMessageBox.Icon.Question, tr("Periodic structure"),
                                 tr("{path.name} contains a periodic structure. Remove periodicity and display a finite structure?", path=path),
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
            dialog.button(QMessageBox.StandardButton.Yes).setText(tr("Yes"))
            dialog.button(QMessageBox.StandardButton.No).setText(tr("No"))
            dialog.setDefaultButton(QMessageBox.StandardButton.No)
            if dialog.exec() == QMessageBox.StandardButton.Yes:
                fmt = open_file_format(path, result.raw)
                reader = read_log_for_input if fmt == "orca-output" else read_structure_file
                self._start_read(path, reader, result, after_open=after_open, show_input=show_input,
                                 log=fmt == "orca-output")
            else:
                self.statusBar().showMessage(tr("Periodic structures are unsupported."), 8000)
                QMessageBox.information(self, tr("Periodic structure"), tr("Periodic structures are unsupported."))
        elif isinstance(result, OpenedStructure):
            self.session = result.session(self.session.calculation)
            self._load_controls(opened_path=path)
            if result.orbitals or result.cube_grid:
                page = self.orbital_panel
            elif result.source.format == "xyz":
                page = self.foundation_panel
            else:
                page = self.input_page
            self.workspace_tabs.setCurrentWidget(page)
            if result.orbitals:
                message = tr("Loaded {count} molecular orbitals from {name}.",
                             count=len(result.orbitals.orbitals), name=path.name)
            elif result.cube_grid:
                message = tr("Loaded {count} Cube fields from {name}.", count=len(result.cube_grid.fields), name=path.name)
            elif result.orbital_error:
                message = tr("Geometry loaded. Molecular orbitals could not be read: {reason}",
                             reason=diagnostic_text(result.orbital_error))
            elif result.record.optimization_method:
                message = tr("Optimized the 3D geometry of {path.name} with Open Babel ({method}).",
                             path=path, method=result.record.optimization_method)
            elif result.record.generated_3d:
                message = tr("Generated a 3D conformer for {path.name} with Open Babel.", path=path)
            elif result.record.removed_periodicity:
                message = tr("Removed periodicity from {path.name}. Displaying a finite structure.", path=path)
            else:
                message = tr("Loaded molecular structure from {path.name}.", path=path)
            self.log.appendPlainText(message)
            self.statusBar().showMessage(message, 8000)
            if after_open:
                after_open()
        elif isinstance(result, Session):
            self._show_native_result(path, result, show_input=show_input)
        elif isinstance(result, LogJobChoices):
            self._choose_log_job(path, result)
        elif isinstance(result, OpenedTrajectory):
            self.workspace_tabs.setCurrentWidget(self.foundation_panel)
            self._show_trajectory(path, result)
        elif isinstance(result, SummaryView):
            self._show_summary(path, result)
        else:
            self._show_log_only(path, result)
            if show_input:
                self.statusBar().showMessage(tr("The log has no unambiguous structure to load into Input."), 10000)

    def _reset_reader(self):
        self._read_show_input = False
        self._read_timer.stop()
        self._after_open = None
        self._read_cancel = None
        self._log_progress = None
        self.read_progress_bar.hide()
        self._read_origin = None
        self._read_future = None
        self._pending_result = None
        self.pending_result_button.hide()
        self.cancel_read_button.hide()
        self.open_file_action.setEnabled(True)
        self.import_action.setEnabled(True)
        self.summary_action.setEnabled(True)

    def _cancel_read(self):
        if self._read_cancel is not None:
            self._read_cancel.set()
        if self._read_future is not None:
            # A reader already parsing may finish independently. Its result is discarded.
            future = self._read_future
            if not future.cancel():
                future.add_done_callback(self._discard_prepared_molden)
                # A cancelled read may be unwinding native I/O. Give the next file its own worker.
                self._reader.shutdown(wait=False, cancel_futures=True)
                self._reader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="orcaview-import")
        if self._pending_result and isinstance(self._pending_result[1], PreparedMolden):
            self._pending_result[1].folder.cleanup()
        self._reset_reader()
        self.statusBar().showMessage(tr("Opening canceled."), 8000)

    @staticmethod
    def _discard_prepared_molden(future):
        if not future.cancelled() and future.exception() is None:
            result = future.result()
            if isinstance(result, PreparedMolden):
                result.folder.cleanup()
