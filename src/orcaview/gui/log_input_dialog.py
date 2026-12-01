"""Show the original ORCA input echoed for each job in a result file."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QVBoxLayout

from orcaview.gui.result_display import report_text
from orcaview.gui.typography import fixed_font
from orcaview.i18n import diagnostic_text, tr


class LogInputDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Log input settings"))
        self.resize(790, 580)
        self.settings = settings
        layout = QVBoxLayout(self)
        self.job_choice = QComboBox()
        self.job_choice.setAccessibleName(tr("Job type"))
        for item in settings:
            if item.job == "Main job":
                job = tr("Main job")
            else:
                job = report_text(item.job) if item.job else tr("ORCA input text")
            self.job_choice.addItem(f"{job} · {tr('Line {value}', value=item.line)}")
        layout.addWidget(self.job_choice)
        self.note = QLabel()
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.text = QPlainTextEdit(readOnly=True)
        self.text.setAccessibleName(tr("ORCA input text"))
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setFont(fixed_font())
        layout.addWidget(self.text, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)
        self.job_choice.currentIndexChanged.connect(self._set_job)
        self._set_job(0)

    def _set_job(self, index):
        settings = self.settings[index]
        self.text.setPlainText(settings.input_text)
        self.note.setText(diagnostic_text(settings.error) if settings.error else "")
        self.note.setVisible(bool(settings.error))
