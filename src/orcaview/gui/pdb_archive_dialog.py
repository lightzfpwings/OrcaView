"""Search and download deposited structures without blocking the desktop."""

from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)

from orcaview.i18n import diagnostic_text, tr
from orcaview.io.pdb_archive import download_entry, search_entries


class _Completion(QObject):
    finished = Signal(object, object, str)


class _ArchiveJob(QRunnable):
    def __init__(self, operation, *args, **kwargs):
        super().__init__()
        self.cancel = Event()
        self.completion = _Completion()
        self.operation, self.args, self.kwargs = operation, args, kwargs

    def run(self):
        try:
            result = self.operation(*self.args, **self.kwargs, cancel=self.cancel)
        except Exception as exc:
            if not self.cancel.is_set():
                self.completion.finished.emit(self, None, str(exc))
            return
        if not self.cancel.is_set():
            self.completion.finished.emit(self, result, "")


class PdbArchiveDialog(QDialog):
    """Save an original coordinate file and optionally return it for opening."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.open_path = None
        self.open_source = None
        self._job = None
        self._results = ()
        self._destination = None
        self.setWindowTitle(tr("Download structures from RCSB PDB"))
        self.resize(720, 430)
        panel = QVBoxLayout(self)
        query_row = QHBoxLayout()
        query_label = QLabel(tr("PDB ID or keywords"))
        self.query = QLineEdit()
        self.query.setObjectName("pdbArchiveQuery")
        self.query.setMaxLength(200)
        self.query.setPlaceholderText(tr("1CRN, 1BNA or DNA duplex"))
        query_label.setBuddy(self.query)
        self.query.setAccessibleName(query_label.text())
        self.search = QPushButton(tr("Search"))
        self.search.setDefault(True)
        self.search.clicked.connect(self._search)
        query_row.addWidget(query_label)
        query_row.addWidget(self.query, 1)
        query_row.addWidget(self.search)
        panel.addLayout(query_row)

        self.dna_only = QCheckBox(tr("Contains a DNA polymer"))
        self.dna_only.setObjectName("pdbArchiveDna")
        self.dna_only.toggled.connect(self._query_changed)
        panel.addWidget(self.dna_only)
        self.query.textChanged.connect(self._query_changed)

        self.results = QTableWidget(0, 5)
        self.results.setObjectName("pdbArchiveResults")
        self.results.setHorizontalHeaderLabels([tr("PDB ID"), tr("Structure title"), tr("Method"),
                                               tr("Resolution (Å)"), tr("Nucleic acid")])
        header = self.results.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.results.verticalHeader().hide()
        self.results.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.results.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.results.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.results.itemSelectionChanged.connect(self._buttons)
        panel.addWidget(self.results, 1)

        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        panel.addWidget(self.status)
        controls = QHBoxLayout()
        format_label = QLabel(tr("Coordinate format"))
        self.format_choice = QComboBox()
        self.format_choice.addItem(tr("PDBx/mmCIF"), "mmcif")
        self.format_choice.addItem(tr("Legacy PDB"), "pdb")
        format_label.setBuddy(self.format_choice)
        self.open_after = QCheckBox(tr("Open after download"))
        self.open_after.setChecked(True)
        controls.addWidget(format_label)
        controls.addWidget(self.format_choice)
        controls.addWidget(self.open_after)
        controls.addStretch()
        panel.addLayout(controls)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        self.download = buttons.addButton(tr("Download…"), QDialogButtonBox.ButtonRole.ActionRole)
        self.download.clicked.connect(self._download)
        panel.addWidget(buttons)
        self._buttons()
        self.query.setFocus()

    def _query_changed(self):
        if self._results:
            self._display_entries(())
            self.status.clear()
        self._buttons()

    def _buttons(self):
        idle = self._job is None
        self.search.setEnabled(idle and (bool(self.query.text().strip()) or self.dna_only.isChecked()))
        self.download.setEnabled(idle and 0 <= self.results.currentRow() < len(self._results))

    def _start(self, status, operation, *args, **kwargs):
        self._job = _ArchiveJob(operation, *args, **kwargs)
        self._job.completion.finished.connect(self._finished)
        for widget in (self.query, self.dna_only, self.format_choice, self.open_after, self.results):
            widget.setEnabled(False)
        self.status.setText(tr(status))
        self._buttons()
        QThreadPool.globalInstance().start(self._job)

    def _search(self):
        if self._job is None:
            self._destination = None
            self._display_entries(())
            self._start("Searching RCSB PDB…", search_entries, self.query.text(), dna_only=self.dna_only.isChecked())

    def _display_entries(self, entries):
        self._results = entries
        self.results.setRowCount(0)
        self.results.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            types = []
            if entry.dna_entities:
                types.append(tr("DNA"))
            if entry.hybrid_entities:
                types.append(tr("DNA/RNA hybrid"))
            columns = (entry.entry_id, entry.title, "; ".join(entry.methods),
                       f"{entry.resolution:g}" if entry.resolution is not None else "", ", ".join(types))
            for column, value in enumerate(columns):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.results.setItem(row, column, item)
        if entries:
            self.results.selectRow(0)
        self._buttons()

    def _download(self):
        row = self.results.currentRow()
        if self._job is not None or not 0 <= row < len(self._results):
            return
        identifier = self._results[row].entry_id
        format_id = self.format_choice.currentData()
        suffix = ".mmcif" if format_id == "mmcif" else ".pdb"
        pattern = tr("PDBx/mmCIF files") + " (*.mmcif *.cif)" if format_id == "mmcif" else tr("PDB files") + " (*.pdb *.ent)"
        selected, _ = QFileDialog.getSaveFileName(
            self, tr("Save deposited coordinate file"), str(Path.home() / (identifier.lower() + suffix)), pattern)
        if not selected:
            return
        target = Path(selected)
        if not target.suffix:
            target = target.with_suffix(suffix)
        self._destination = target, target.exists() or target.is_symlink()
        self._start("Downloading coordinates…", download_entry, identifier, format_id)

    @Slot(object, object, str)
    def _finished(self, job, result, error):
        if job is not self._job:
            return
        self._job = None
        for widget in (self.query, self.dna_only, self.format_choice, self.open_after, self.results):
            widget.setEnabled(True)
        self._buttons()
        if error:
            self.status.setText(diagnostic_text(error))
            return
        if self._destination is None:
            self._display_entries(result)
            if result:
                self.status.setText(tr("Found {count} entries. Refine the search to see different matches.", count=len(result)))
            else:
                self.status.setText(tr("No matching PDB entries."))
            return
        target, overwrite = self._destination
        try:
            path = result.save(target, overwrite=overwrite)
        except (ValueError, OSError) as exc:
            self.status.setText(diagnostic_text(exc))
            return
        if self.open_after.isChecked():
            self.open_path, self.open_source = path, result.source
            self.accept()
        else:
            self.status.setText(tr("Saved {path.name}.", path=path))

    def done(self, result):
        if self._job is not None:
            self._job.cancel.set()
            self._job.completion.finished.disconnect(self._finished)
            self._job = None
        super().done(result)
