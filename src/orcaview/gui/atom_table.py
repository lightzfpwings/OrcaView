"""Read Cartesian coordinates and atom-axis results directly from the selected frame."""

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QStyledItemDelegate, QTableView

from orcaview.gui.typography import fixed_font
from orcaview.i18n import tr


class _CoordinateDelegate(QStyledItemDelegate):
    field_length = len("-0.000000")

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        # Center a common numeric field. Figure spaces reserve the sign and
        # integer places without adding padding to the actual cell value.
        option.text = option.text.rjust(self.field_length, "\u2007")
        option.displayAlignment = Qt.AlignmentFlag.AlignCenter


class _AtomCoordinateModel(QAbstractTableModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.coordinate_font = parent.coordinate_font
        self.snapshot = self.dataset = None
        self.axis_rows = {}
        self.headings = [tr("No."), tr("Element"), tr("Result"), "X", "Y", "Z"]

    def set_snapshot(self, snapshot, dataset):
        self.beginResetModel()
        self.snapshot, self.dataset = snapshot, dataset
        self.axis_rows = {atom_id: i for i, atom_id in enumerate(dataset.axes[0].ids)} if dataset else {}
        self.headings[2] = tr("Result / {unit}", unit=dataset.unit) if dataset else tr("Result")
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.snapshot is None else len(self.snapshot.atom_ids)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headings)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(self.headings):
            if role == Qt.ItemDataRole.DisplayRole:
                return self.headings[section]
            if role == Qt.ItemDataRole.ToolTipRole and section == 0:
                return tr("Atom number in the current geometry, starting at 1")
        return super().headerData(section, orientation, role)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row, col = index.row(), index.column()
        if role == Qt.ItemDataRole.UserRole:
            return self.snapshot.atom_ids[row]
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return (Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter) if col >= 3 else Qt.AlignmentFlag.AlignCenter
        if role == Qt.ItemDataRole.FontRole and col >= 3:
            return self.coordinate_font
        if role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return None
        atom = self.snapshot.molecule.atoms[row]
        if col >= 3:
            value = getattr(atom, "xyz"[col - 3])
            return str(value) if role == Qt.ItemDataRole.ToolTipRole else f"{value:.6f}"
        if col == 0:
            return str(row + 1)
        if col == 1:
            return atom.element
        if self.dataset is None:
            return "—"
        axis_row = self.axis_rows.get(self.snapshot.atom_ids[row])
        if axis_row is None:
            return tr("Off-axis")
        if self.dataset.array_ref is not None:
            return tr("Not loaded")
        value = self.dataset.values[axis_row] if self.dataset.values is not None else None
        return tr("Missing") if value is None else str(value)


class AtomCoordinateTable(QTableView):
    selection_changed = Signal()

    def __init__(self):
        super().__init__()
        self.coordinate_font = fixed_font()
        self._coordinates = _CoordinateDelegate(self)
        self.setModel(_AtomCoordinateModel(self))
        self.selectionModel().selectionChanged.connect(self.selection_changed)
        self.setColumnHidden(2, True)
        self.setObjectName("foundationAtoms")
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setMinimumWidth(230)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(37)
        header = self.horizontalHeader()
        header.setSectionsClickable(False)
        header.setSortIndicatorShown(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        for column in (3, 4, 5):
            self.setItemDelegateForColumn(column, self._coordinates)

    def set_snapshot(self, snapshot, data=None):
        dataset = data if data is not None and len(data.axes) == 1 and data.axes[0].kind == "atom" else None
        model = self.model()
        if snapshot is not model.snapshot or dataset is not model.dataset:
            if snapshot is not model.snapshot:
                # At a fixed precision only the two extremes can produce the widest text.
                low = high = 0.
                atoms = snapshot.molecule.atoms if snapshot is not None else ()
                for atom in atoms:
                    low = min(low, atom.x, atom.y, atom.z)
                    high = max(high, atom.x, atom.y, atom.z)
                self._coordinates.field_length = max(len("-0.000000"), len(f"{low:.6f}"), len(f"{high:.6f}"))
            with QSignalBlocker(self):
                model.set_snapshot(snapshot, dataset)
                self.setColumnHidden(2, dataset is None)
                if dataset is not None:
                    self.resizeColumnToContents(2)
                self._size_columns()
        if dataset is not None:
            return tr("Per-atom values / {unit}    ·    Coordinates Å", unit=dataset.unit)
        return tr("Atomic coordinates / Å")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._size_columns()

    def _size_columns(self):
        # Split any spare width 3:3:4:4:4. Below the natural text width,
        # retain complete numbers and let the viewport scroll horizontally.
        available = self.viewport().width() - self.columnWidth(2)
        metrics = QFontMetrics(self.coordinate_font)
        margin = 18  # cell padding, native focus margins and grid line
        coordinate_minimum = metrics.horizontalAdvance("0" * self._coordinates.field_length) + margin
        # Let the two short identity columns give up spare padding first.
        # Keep room for both header labels as well as multi-digit atom indices.
        model = self.model()
        identity_text = (*model.headings[:2], str(model.rowCount()))
        identity_minimum = max(self.fontMetrics().horizontalAdvance(label) for label in identity_text) + margin
        identity_width = max(identity_minimum, min(available // 6, (available - 3 * coordinate_minimum) // 2))
        coordinate_width = max(coordinate_minimum, (available - 2 * identity_width) // 3)
        for column in (0, 1):
            self.setColumnWidth(column, identity_width)
        for column in (3, 4, 5):
            self.setColumnWidth(column, coordinate_width)
