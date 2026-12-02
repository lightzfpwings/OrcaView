"""Construct the orbital browser sidebar, surface controls and viewport."""


from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QSizePolicy, QSplitter, QTableWidget, QVBoxLayout, QWidget,
)

from orcaview.gui.numeric_fields import DecimalField
from orcaview.gui.orbital_composition import OrbitalDecomposition
from orcaview.gui.orbital_viewport import OrbitalViewport, PHASE_COLORS
from orcaview.i18n import tr
from orcaview.results.orbital_surface import SURFACE_QUALITIES


PHASE_PALETTES = {
    "Blue / orange": (PHASE_COLORS[1], PHASE_COLORS[-1]),
    "Red / blue": ("#cf4547", "#386dc4"),
    "Green / purple": ("#2c926b", "#8855b5"),
    "Teal / gold": ("#11898b", "#cf942f"),
    "Cyan / magenta": ("#1695a8", "#bf438a"),
    "Indigo / lime": ("#514fa1", "#91b93b"),
    "Navy / coral": ("#304d79", "#de7869"),
    "Violet / amber": ("#8254ac", "#dfa426"),
    "Charcoal / silver": ("#454b56", "#aeb9c4"),
}


def phase_swatch(positive, negative):
    swatch = QPixmap(26, 14)
    swatch.fill(Qt.GlobalColor.transparent)
    with QPainter(swatch) as painter:
        painter.fillRect(0, 1, 12, 12, QColor(positive))
        painter.fillRect(14, 1, 12, 12, QColor(negative))
    return QIcon(swatch)


class _OrbitalCombo(QComboBox):
    def __init__(self, label):
        super().__init__()
        self.setAccessibleName(label)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.setMinimumContentsLength(6)
        # Use list rows so the macOS menu checkmark does not consume their text area.
        self.setStyleSheet("""
            QComboBox { combobox-popup: 0; }
            QAbstractItemView { border: 1px solid #DDD5CB; }
            QAbstractItemView::item { padding: 3px 8px; }
        """)

    def showPopup(self):
        view = self.view()
        content_width = view.sizeHintForColumn(self.modelColumn()) + 2*view.frameWidth()
        view.setMinimumWidth(max(self.width(), content_width))
        super().showPopup()
        # Some styles still position the first list row over the closed field.
        popup = view.window()
        field = QRect(self.mapToGlobal(QPoint()), self.size())
        if popup.isVisible() and popup.geometry().intersects(field):
            screen = self.screen().availableGeometry()
            below, above = field.bottom()+1, field.top()-popup.height()
            if below+popup.height() <= screen.bottom()+1:
                top = below
            elif above >= screen.top():
                top = above
            else:
                return  # retain Qt's scrolling popup on short screens
            left = field.right()+1-popup.width() if self.isRightToLeft() else field.left()
            popup.move(max(screen.left(), min(left, screen.right()+1-popup.width())), top)


def _label(text, buddy, row):
    label = QLabel(text)
    label.setBuddy(buddy)
    row.addWidget(label)
    row.addWidget(buddy)
    return label


def build_orbital_layout(panel):
    layout = QVBoxLayout(panel)
    panel.title = QLabel()
    panel.title.setObjectName("heading")
    panel.title.setTextFormat(Qt.TextFormat.PlainText)
    panel.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    layout.addWidget(panel.title)
    panes = QSplitter(Qt.Orientation.Horizontal)
    sidebar = QWidget()
    side = QVBoxLayout(sidebar)
    side.setContentsMargins(0, 0, 8, 0)
    set_row = QHBoxLayout()
    panel.representation = QComboBox()
    panel.representation.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    panel.representation_label = _label(tr("Orbital set"), panel.representation, set_row)
    set_row.setStretch(1, 1)
    side.addLayout(set_row)
    spin_row = QHBoxLayout()
    panel.spin = QComboBox()
    panel.spin_label = _label(tr("Spin"), panel.spin, spin_row)
    spin_row.setStretch(1, 1)
    side.addLayout(spin_row)
    panel.grid_info = QLabel()
    panel.grid_info.setWordWrap(True)
    panel.grid_info.setTextFormat(Qt.TextFormat.PlainText)
    side.addWidget(panel.grid_info)
    panel.analysis_button = QPushButton(tr("Wavefunction analysis…"))
    panel.analysis_button.setToolTip(tr("Calculate surface electrostatic potential, density fields, ELF, LOL, atomic populations and natural bond orbitals."))
    panel.analysis_button.hide()
    panel.analysis_button.clicked.connect(panel._open_analysis)
    side.addWidget(panel.analysis_button)
    panel.table = QTableWidget(0, 4)
    panel.table.verticalHeader().hide()
    panel.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    panel.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    panel.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    panel.table.setAlternatingRowColors(True)
    header = panel.table.horizontalHeader()
    header.setDefaultSectionSize(72)
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setStretchLastSection(True)
    side.addWidget(panel.table, 1)
    panes.addWidget(sidebar)
    scene = QWidget()
    right = QVBoxLayout(scene)
    right.setContentsMargins(4, 0, 0, 0)
    controls = QHBoxLayout()
    panel.level = DecimalField()
    panel.level.setKeyboardTracking(False)
    panel.level_label = _label(tr("Isovalue |ψ|"), panel.level, controls)
    panel.level_unit = QLabel("a<sub>0</sub><sup>−3/2</sup>")
    controls.addWidget(panel.level_unit)
    controls.addSpacing(14)
    panel.quality = _OrbitalCombo(tr("Surface quality"))
    for key, preset in SURFACE_QUALITIES.items():
        panel.quality.addItem(tr(preset.label), key)
    _label(tr("Surface quality"), panel.quality, controls)
    controls.addStretch()
    panel.fast_interaction = QCheckBox(tr("Fast interaction"))
    panel.fast_interaction.setToolTip(tr("Use fewer GPU pixels while moving the view and restore full resolution when it stops."))
    controls.addWidget(panel.fast_interaction)
    right.addLayout(controls)
    palette_row = QHBoxLayout()
    panel.palette_choice = _OrbitalCombo(tr("Colors"))
    panel.palette_choice.setIconSize(QSize(26, 14))
    for name, pair in PHASE_PALETTES.items():
        panel.palette_choice.addItem(phase_swatch(*pair), tr(name), name)
    panel.palette_choice.addItem(tr("Custom"), "custom")
    _label(tr("Colors"), panel.palette_choice, palette_row)
    panel.color_buttons = {}
    for sign, label in ((1, "Positive phase"), (-1, "Negative phase")):
        button = QPushButton(tr(label))
        button.clicked.connect(lambda checked=False, s=sign: panel._choose_color(s))
        panel.color_buttons[sign] = button
        palette_row.addWidget(button)
    palette_row.addStretch()
    right.addLayout(palette_row)
    surface_panes = QSplitter(Qt.Orientation.Horizontal)
    panel.viewport = OrbitalViewport()
    results_pane = QWidget()
    surface_panes.addWidget(panel.viewport)
    surface_panes.addWidget(results_pane)
    surface_panes.setChildrenCollapsible(False)
    surface_panes.setStretchFactor(0, 1)
    surface_panes.setSizes([520, 260])
    panel.decomposition = OrbitalDecomposition(results_pane)
    side.addWidget(panel.decomposition)
    right.addWidget(surface_panes, 1)
    panes.addWidget(scene)
    panes.setChildrenCollapsible(False)
    panes.setSizes([340, 780])
    panes.setStretchFactor(1, 1)
    layout.addWidget(panes, 1)
    panel.status = QLabel()
    panel.status.setTextFormat(Qt.TextFormat.PlainText)
    panel.status.setWordWrap(True)
    layout.addWidget(panel.status)
