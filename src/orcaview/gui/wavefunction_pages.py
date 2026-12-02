"""Build the field, population and natural bond orbital analysis pages."""


from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QTableWidget, QVBoxLayout, QWidget,
)

from orcaview.gui.numeric_fields import DecimalField
from orcaview.i18n import tr
from orcaview.results.field_catalog import DEFAULT_ESP_LIMIT, ESP_BLUE, ESP_RED
from orcaview.results.localization_fields import FIELDS


def _number(minimum, maximum, value, step, decimals=2):
    box = DecimalField()
    box.setDecimals(decimals)
    box.setRange(minimum, maximum)
    box.setSingleStep(step)
    box.setValue(value)
    box.setKeyboardTracking(False)
    return box


def _table():
    table = QTableWidget()
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setAlternatingRowColors(True)
    table.verticalHeader().hide()
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    return table


def _form_page(tabs, name):
    page = QWidget()
    layout = QVBoxLayout(page)
    form = QFormLayout()
    layout.addLayout(form)
    tabs.addTab(page, tr(name))
    return form, layout


def add_field_page(dialog):
    form, body = _form_page(dialog.tabs, "Real-space fields")
    dialog.field = QComboBox()
    for key, label in FIELDS.items():
        dialog.field.addItem(tr(label), key)
    dialog.field.insertItem(2, tr("ESP on electron density surface"), "surface-esp")
    dialog.field.setItemData(dialog.field.findData("charge-density"),
                           tr("Electronic charge is −e per electron. Nuclear point charges enter the ESP."),
                           Qt.ItemDataRole.ToolTipRole)
    dialog.spacing = _number(.025, 2., .20, .025, 3)
    dialog.padding = _number(.10, 20., 2., .25)
    dialog.level = _number(.00001, 1., .75, .05, 5)
    for label, box in (("Field", dialog.field), ("Grid spacing (Å)", dialog.spacing),
                       ("Grid margin (Å)", dialog.padding), ("Isovalue", dialog.level)):
        form.addRow(tr(label), box)
    dialog.field_form = form
    dialog.level_label = form.labelForField(dialog.level)
    dialog.color_limit = _number(.0001, 100., DEFAULT_ESP_LIMIT, .01, 4)
    form.addRow(tr("ESP color limit ± (Eh/e)"), dialog.color_limit)
    dialog.legend = QWidget()
    legend = QVBoxLayout(dialog.legend)
    legend.setContentsMargins(0, 4, 0, 4)
    bar = QFrame()
    bar.setFixedHeight(12)
    bar.setStyleSheet(f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
                      f"stop:0 rgb{ESP_RED}, stop:0.5 white, stop:1 rgb{ESP_BLUE});")
    legend.addWidget(bar)
    marks = QHBoxLayout()
    dialog.red_mark, dialog.blue_mark = QLabel(), QLabel()
    marks.addWidget(dialog.red_mark)
    marks.addStretch()
    marks.addWidget(QLabel("0"))
    marks.addStretch()
    marks.addWidget(dialog.blue_mark)
    legend.addLayout(marks)
    body.addWidget(dialog.legend)
    dialog.legend.hide()
    form.setRowVisible(dialog.color_limit, False)
    dialog.field_info = QLabel()
    dialog.field_info.setWordWrap(True)
    body.addWidget(dialog.field_info)
    body.addStretch()


def add_population_page(dialog):
    form, body = _form_page(dialog.tabs, "Charges and spin")
    dialog.method = QComboBox()
    for key, label in (("mulliken", "Mulliken"), ("lowdin", "Löwdin"), ("npa", "Natural population (NPA)")):
        dialog.method.addItem(tr(label), key)
    form.addRow(tr("Method"), dialog.method)
    dialog.pop_table = _table()
    body.addWidget(dialog.pop_table, 1)
    dialog.pop_info = QLabel()
    dialog.pop_info.setWordWrap(True)
    body.addWidget(dialog.pop_info)


def add_bond_page(dialog):
    form, body = _form_page(dialog.tabs, "Natural bond orbitals")
    dialog.threshold = _number(.501, 1., .95, .01, 3)
    form.addRow(tr("Minimum occupancy fraction"), dialog.threshold)
    dialog.bond_view = QComboBox()
    for key, label in (("bonds", "Lewis and antibonding orbitals"), ("all", "All orbitals"),
                       ("e2", "Donor–acceptor E(2)")):
        dialog.bond_view.addItem(tr(label), key)
    form.addRow(tr("Show"), dialog.bond_view)
    dialog.bond_table = _table()
    body.addWidget(dialog.bond_table, 1)
    dialog.bond_info = QLabel()
    dialog.bond_info.setWordWrap(True)
    body.addWidget(dialog.bond_info)
