"""Choose a molecule and optional geometry preparation before importing RDKit JSON."""

from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QVBoxLayout

from orcaview.i18n import tr


class RDKitOpenDialog(QDialog):
    def __init__(self, filename, names, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Open RDKit structure"))
        layout = QVBoxLayout(self)
        label = QLabel(filename)
        label.setWordWrap(True)
        layout.addWidget(label)

        form = QFormLayout()
        self.records = QComboBox()
        self.records.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.records.setMinimumContentsLength(20)
        for index, name in enumerate(names, 1):
            self.records.addItem(f"{index}. {name}", index)
        form.addRow(tr("Molecule record"), self.records)
        self.optimize = QCheckBox(tr("Optimize 3D geometry with Open Babel"))
        form.addRow(self.optimize)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Open | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def options(self):
        return self.records.currentData(), self.optimize.isChecked()
