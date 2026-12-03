"""Column sizing and access to the original values in the Result inspector."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QHeaderView

    from orcaview.gui.result_detail_table import LogTableModel, ResultDetailTable
    from orcaview.gui.result_table import enable_table_copy
except ModuleNotFoundError as exc:
    if not (exc.name and exc.name.startswith("PySide6")):
        raise
    QApplication = None


_PROPERTY_HEADERS = ("Value", "Unit", "Calculation context", "Log line")


@unittest.skipUnless(QApplication, "Optional Qt dependency is not installed")
class ResultDetailTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.table = ResultDetailTable()
        self.model = LogTableModel(self.table)
        self.table.setModel(self.model)
        self.table.resize(420, 165)
        self.table.show()
        self.addCleanup(self.table.close)

    def _show_property_rows(self, rows):
        self.model.set_table(_PROPERTY_HEADERS, rows, property_rows=True)
        self.app.processEvents()

    def _column_widths(self):
        return tuple(self.table.columnWidth(column) for column in range(self.model.columnCount()))

    def test_property_widths_follow_the_pane_and_ignore_cell_lengths_and_row_count(self):
        self._show_property_rows(((-5.0706, "eV", "α spin", 606),))
        widths = self._column_widths()
        available = self.table.viewport().width()
        header = self.table.horizontalHeader()
        self.assertEqual(sum(widths), available)
        self.assertEqual(header.sectionResizeMode(0), QHeaderView.ResizeMode.Fixed)
        for column in (1, 3):
            self.assertEqual(widths[column], max(available // 10, header.sectionSizeHint(column)))
        self.assertAlmostEqual(widths[0], widths[2], delta=1)

        self._show_property_rows(((-264.0872027108, "kcal mol⁻¹", "A much longer calculation context", 1500606),) * 30)
        self.assertGreater(self.table.verticalScrollBar().maximum(), 0)
        self.assertEqual(self._column_widths(), widths)

        self.table.resize(1150, 165)
        self.app.processEvents()
        expanded = self._column_widths()
        self.assertEqual(sum(expanded), self.table.viewport().width())
        self.assertTrue(all(new > old for new, old in zip(expanded, widths)))
        for width, proportion in zip(expanded, (0.40, 0.10, 0.40, 0.10)):
            self.assertAlmostEqual(width / sum(expanded), proportion, delta=0.002)

    def test_property_alignment_and_copy_preserve_the_original_text(self):
        enable_table_copy(self.table)
        context = "A much longer calculation context"
        self._show_property_rows(((-264.0872027108, "Eh", context, 1500606),))
        for column, horizontal in enumerate((Qt.AlignRight, Qt.AlignHCenter, Qt.AlignHCenter, Qt.AlignRight)):
            index = self.model.index(0, column)
            self.assertEqual(index.data(Qt.TextAlignmentRole), Qt.AlignVCenter | horizontal)
            self.assertEqual(self.model.headerData(column, Qt.Horizontal, Qt.TextAlignmentRole),
                             Qt.AlignCenter)
        self.assertEqual(self.model.index(0, 2).data(Qt.ToolTipRole), context)
        self.assertEqual(self.model.headerData(2, Qt.Horizontal, Qt.ToolTipRole), "Calculation context")

        self.table.selectRow(0)
        self.table.actions()[0].trigger()
        self.assertEqual(self.app.clipboard().text(), f"-264.0872027108\tEh\t{context}\t1500606")
        self.table.actions()[1].trigger()
        self.assertEqual(self.app.clipboard().text().splitlines()[0], "\t".join(_PROPERTY_HEADERS))

    def test_signed_numbers_are_drawn_in_a_centered_field_with_a_shared_right_edge(self):
        self.table.setStyleSheet("""
            QTableView { color: black; selection-color: black; }
            QTableView::item { background-color: white; padding: 3px; }
            QTableView::item:selected { background-color: #f2e4e6; }
        """)
        positive, negative = (10, "Eh", "", 5), (-10, "Eh", "", 15)

        def ink_pixels(row, column):
            rect = self.table.visualRect(self.model.index(row, column))
            image = self.table.viewport().grab(rect).toImage().scaled(rect.size())
            return [(x, y) for x in range(4, image.width() - 4) for y in range(4, image.height() - 4)
                    if image.pixelColor(x, y).lightness() < 100]

        def ink_bounds(row, column):
            columns = [x for x, _ in ink_pixels(row, column)]
            return min(columns), max(columns)

        def digit_height(row, right):
            rows = [y for x, y in ink_pixels(row, 0) if x >= right - 4]
            return max(rows) - min(rows)

        for width in (420, 620):
            with self.subTest(width=width):
                self.table.resize(width, 165)
                self._show_property_rows((positive, negative))
                positive_left, positive_right = ink_bounds(0, 0)
                negative_left, negative_right = ink_bounds(1, 0)
                self.assertLess(negative_left, positive_left)
                self.assertAlmostEqual(positive_right, negative_right, delta=1)
                self.assertAlmostEqual(digit_height(0, positive_right), digit_height(1, negative_right), delta=1)
                self.assertAlmostEqual((negative_left + negative_right) / 2, self.table.columnWidth(0) / 2, delta=2)
                self.assertAlmostEqual(ink_bounds(0, 3)[1], ink_bounds(1, 3)[1], delta=1)
                self.table.selectRow(0)
                self.assertEqual(ink_bounds(0, 0), (positive_left, positive_right))

                # Switching between properties with one row each also allows for the sign.
                self._show_property_rows((positive,))
                self.assertEqual(ink_bounds(0, 0), (positive_left, positive_right))
                self._show_property_rows((negative,))
                self.assertEqual(ink_bounds(0, 0), (negative_left, negative_right))

    def test_spectrum_keeps_its_own_columns_when_switching_views(self):
        rows = ((-5.0706, "eV", "α spin", 606),)
        self._show_property_rows(rows)
        property_widths = self._column_widths()

        headers = ("Mode", "Frequency / cm⁻¹", "Column C", "Column D", "Column E")
        self.model.set_table(headers, ((1, 1234.5, 0, 0, 42),))
        self.app.processEvents()
        self.assertEqual(self.model.columnCount(), 5)
        self.assertEqual(self.model.index(0, 4).data(), "42")
        self.assertEqual(self.table.horizontalHeader().sectionResizeMode(4), QHeaderView.ResizeMode.ResizeToContents)

        self._show_property_rows(rows)
        self.assertEqual(self._column_widths(), property_widths)
