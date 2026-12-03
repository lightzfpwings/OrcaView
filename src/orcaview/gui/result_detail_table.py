"""Read-only detail tables for properties and spectra in an ORCA log."""

from PySide6.QtCore import QAbstractTableModel, QEvent, QModelIndex, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableView,
)

from orcaview.gui.result_display import report_text


_PROPERTY_MINIMUM_WIDTH = 240
_NUMBER_COLUMNS = (0, 3)
_MISSING_VALUE = "—"


class _CenteredNumberDelegate(QStyledItemDelegate):
    """Right-align numbers within a shared field centered in each column."""

    def __init__(self, parent):
        super().__init__(parent)
        self.widths = {}

    def _field_width(self, item, index):
        column = index.column()
        key = column, item.font.key()
        if key not in self.widths:
            width = 0
            for row in index.model().rows:
                if row[column] is None:
                    continue
                text = str(row[column])
                # Reserve space for a sign even when this series has only positive values.
                if column == 0 and not text.startswith(("-", "+", "−")):
                    text = "-" + text
                width = max(width, item.fontMetrics.horizontalAdvance(text))
            self.widths[key] = width
        return self.widths[key]

    def paint(self, painter, option, index):
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        widget = item.widget
        style = widget.style()
        control = QStyle.ControlElement.CE_ItemViewItem
        if item.text == _MISSING_VALUE:
            item.displayAlignment = Qt.AlignmentFlag.AlignCenter
            style.drawControl(control, item, painter, widget)
            return

        text_rect = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, item, widget)
        margin = style.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, item, widget) + 1
        inset = max(0, (text_rect.width() - 2 * margin - self._field_width(item, index)) // 2)
        # Leave room on the left for glyph rounding without moving the shared right edge.
        text_rect.adjust(margin, 0, -margin - inset, 0)
        text = item.fontMetrics.elidedText(item.text, item.textElideMode, text_rect.width())
        item.text = ""
        style.drawControl(control, item, painter, widget)

        role = (QPalette.ColorRole.HighlightedText if item.state & QStyle.StateFlag.State_Selected
                else QPalette.ColorRole.Text)
        enabled = bool(item.state & QStyle.StateFlag.State_Enabled)
        painter.save()
        painter.setFont(item.font)
        style.drawItemText(painter, text_rect, int(item.displayAlignment), item.palette, enabled, text, role)
        painter.restore()


class LogTableModel(QAbstractTableModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.columns = ()
        self.rows = ()
        self.property_rows = False

    def set_table(self, columns, rows, *, property_rows=False):
        headings = tuple(report_text(key) for key in columns)
        self.beginResetModel()
        self.columns, self.rows, self.property_rows = headings, rows, property_rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            value = self.rows[index.row()][index.column()]
            return _MISSING_VALUE if value is None else str(value)
        if self.property_rows and role == Qt.ItemDataRole.TextAlignmentRole:
            if index.column() in _NUMBER_COLUMNS:
                return Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight
            return Qt.AlignmentFlag.AlignCenter

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(self.columns):
            if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
                return self.columns[section]
            if self.property_rows and role == Qt.ItemDataRole.TextAlignmentRole:
                return Qt.AlignmentFlag.AlignCenter
        return super().headerData(section, orientation, role)


class ResultDetailTable(QTableView):
    def __init__(self):
        super().__init__()
        self._number_delegate = _CenteredNumberDelegate(self)
        self._property_mode = None
        self.setObjectName("logValues")
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.verticalHeader().hide()

    def reset(self):
        super().reset()
        model = self.model()
        property_rows = isinstance(model, LogTableModel) and model.property_rows
        self._number_delegate.widths.clear()
        if property_rows != self._property_mode:
            self._property_mode = property_rows
            self._configure_columns(property_rows)
        if property_rows:
            self._size_property_columns()

    def _configure_columns(self, property_rows):
        header = self.horizontalHeader()
        for column in _NUMBER_COLUMNS:
            self.setItemDelegateForColumn(column, self._number_delegate if property_rows else None)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed if property_rows
                                    else QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(not property_rows)
        # Keep the same viewport width when a property spans several rows.
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn if property_rows
                                        else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setWordWrap(not property_rows)

    def viewportEvent(self, event):
        handled = super().viewportEvent(event)
        if (event.type() == QEvent.Type.Resize and self._property_mode
                and event.size().width() != event.oldSize().width()):
            self._size_property_columns()
        return handled

    def _size_property_columns(self):
        header = self.horizontalHeader()
        unit_min = header.sectionSizeHint(1)
        line_min = header.sectionSizeHint(3)
        minimum = unit_min + line_min + 2 * header.minimumSectionSize()
        width = max(self.viewport().width(), _PROPERTY_MINIMUM_WIDTH, minimum)
        # Aim for 4:1:4:1 and leave enough room for the two short column titles.
        unit = max(width // 10, unit_min)
        line = max(width // 10, line_min)
        remaining = width - unit - line
        for column, size in enumerate((remaining // 2, unit, remaining - remaining // 2, line)):
            header.resizeSection(column, size)
