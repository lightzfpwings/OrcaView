"""Widgets and layout of the Result workspace."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy,
    QSplitter, QStackedWidget, QTabWidget, QTreeWidget, QVBoxLayout, QWidget,
)

from orcaview.gui import typography
from orcaview.gui.atom_table import AtomCoordinateTable
from orcaview.gui.project_navigation import WrappingTreeLabel
from orcaview.gui.result_detail_table import LogTableModel, ResultDetailTable
from orcaview.gui.result_table import CalculationResultTable, enable_table_copy
from orcaview.gui.spectrum_preview import SpectrumPreview
from orcaview.gui.viewport import MoleculeViewport
from orcaview.i18n import tr


_PANE_SPACING = 8

STYLE = """
QWidget#foundationPanel { background: #FAF7F2; }
QLabel#foundationTitle { color: #372F2D; font-size: 22px; font-weight: $heading_weight; }
QLabel#sectionTitle { color: #372F2D; font-size: 14px; font-weight: $section_weight; padding: 8px 0; }
QTabBar#resultInspectorTabs::tab { padding: 8px 7px; }
QLabel#foundationDetails { color: #372F2D; padding: 10px 8px; }
QFrame#resultExplanation { background: #F5F0E9; border: 1px solid #DDD5CB; border-radius: 6px; }
QLabel#resultExplanationTitle { color: #76394D; font-weight: $section_weight; }
QLabel#resultExplanationText { color: #372F2D; }
QLabel#bondLength { color: #76394D; font-weight: $section_weight; padding: 8px; }
QPushButton#atomicPopulations, QPushButton#designResultGeometry { padding: 7px 6px; }
QScrollArea, QScrollArea > QWidget > QWidget { background: #FFFDF9; border: none; }
QTreeWidget { background: #FFFDF9; border: 1px solid #DDD5CB; border-radius: 6px; padding: 4px; }
QTreeWidget::item { padding: 8px 3px; }
QTreeWidget::item:selected { color: #904359; background: #F2E4E6; }
QTableView { background: #FFFDF9; alternate-background-color: #FAF7F2; gridline-color: #DDD5CB; border: 1px solid #DDD5CB; border-radius: 6px; }
QTableView#resultDatasets, QStackedWidget#resultValuesFrame, QFrame#resultInspectorFrame {
    background: #FFFDF9; border: 1px solid #B2A397; border-radius: 6px;
}
QTableView#foundationAtoms, QTableView#logValues { border: none; }
QTableView#logValues { selection-color: #904359; }
QTabWidget#resultInspector::pane { border: none; background: #FFFDF9; }
QHeaderView::section { background: #FAF7F2; padding: 7px 3px; border: none; border-bottom: 1px solid #DDD5CB; color: #70635F; }
QTableView::item { padding: 3px; }
QTableView::item:selected { background: #F2E4E6; color: #904359; }
QSplitter::handle { background: transparent; }
"""


def _label(text="", name=None):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if name:
        label.setObjectName(name)
    return label


def _result_toolbar(panel, layout):
    panel.title = _label(tr("Result"), "foundationTitle")
    panel.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    header = QHBoxLayout()
    header.addWidget(panel.title, 1)
    panel.curve_button = QPushButton(tr("Optimization curve…"))
    panel.curve_button.setObjectName("optimizationCurve")
    panel.curve_button.clicked.connect(panel._open_curve)
    panel.irc_button = QPushButton(tr("IRC path…"))
    panel.irc_button.setObjectName("ircPath")
    panel.irc_button.clicked.connect(panel._open_irc)
    panel.neb_button = QPushButton(tr("NEB-TS path…"))
    panel.neb_button.setObjectName("nebPath")
    panel.neb_button.clicked.connect(panel._open_neb)
    panel.modes_button = QPushButton(tr("Vibrational modes…"))
    panel.modes_button.setObjectName("vibrationalModes")
    panel.modes_button.clicked.connect(lambda: panel._open_modes())
    panel.continue_input_button = QPushButton(tr("Continue in Input"))
    panel.continue_input_button.clicked.connect(panel.continue_input_requested)
    for button in (panel.curve_button, panel.irc_button, panel.neb_button, panel.modes_button, panel.continue_input_button):
        header.addWidget(button)
        button.hide()
    layout.addLayout(header)


def _navigation_pane(panel):
    left = QWidget()
    navigation = QVBoxLayout(left)
    navigation.setContentsMargins(0, 0, 0, 0)
    navigation.setSpacing(_PANE_SPACING)
    navigation.addWidget(_label(tr("Calculation results"), "sectionTitle"))
    panel.datasets = CalculationResultTable()
    panel.datasets.horizontalHeader().hide()
    navigation.addWidget(panel.datasets, 3)
    navigation.addWidget(_label(tr("Spectra"), "sectionTitle"))
    panel.spectra = QTreeWidget()
    panel.spectra.setObjectName("resultSpectra")
    panel.spectra.setHeaderHidden(True)
    panel.spectra.setRootIsDecorated(False)
    panel.spectra.setItemDelegateForColumn(0, WrappingTreeLabel(panel.spectra))
    panel.spectra.setTextElideMode(Qt.TextElideMode.ElideNone)
    panel.spectra.setMinimumWidth(165)
    navigation.addWidget(panel.spectra, 2)
    panel.spectrum_preview = SpectrumPreview()
    navigation.addWidget(panel.spectrum_preview)
    return left


def _geometry_pane(panel):
    panel.geometry_pane = QWidget()
    scene = QVBoxLayout(panel.geometry_pane)
    scene.setContentsMargins(0, 0, 0, 0)
    panel.viewport = MoleculeViewport(result_view=True)
    panel.viewport.setMinimumWidth(220)
    panel.viewport.setObjectName("foundationViewport")
    scene.addWidget(panel.viewport, 1)
    panel.design_button = QPushButton(tr("Use in design"))
    panel.design_button.setObjectName("designResultGeometry")
    panel.design_button.setToolTip(tr("Use the displayed geometry in the design workspace. You can undo this replacement."))
    panel.design_button.setEnabled(False)
    panel.design_button.clicked.connect(panel._request_design)
    scene_actions = QHBoxLayout()
    scene_actions.addStretch()
    panel.population_button = QPushButton(tr("Atomic populations…"))
    panel.population_button.setObjectName("atomicPopulations")
    panel.population_button.clicked.connect(panel._configure_populations)
    panel.population_button.hide()
    scene_actions.addWidget(panel.population_button)
    scene_actions.addWidget(panel.design_button)
    scene_actions.addStretch()
    scene.addLayout(scene_actions)
    return panel.geometry_pane


def _inspector_pane(panel):
    right = QWidget()
    table_layout = QVBoxLayout(right)
    table_layout.setContentsMargins(0, 0, 0, 0)
    table_layout.setSpacing(_PANE_SPACING)
    panel.table_title = _label(tr("Atomic coordinates / Å"), "sectionTitle")
    table_layout.addWidget(panel.table_title)
    panel.atoms = AtomCoordinateTable()
    panel.log_table = ResultDetailTable()
    panel.log_model = LogTableModel(panel.log_table)
    panel.log_table.setModel(panel.log_model)
    enable_table_copy(panel.atoms)
    enable_table_copy(panel.log_table)
    panel.tables = QStackedWidget()
    panel.tables.setObjectName("resultValuesFrame")
    panel.tables.setFrameShape(QFrame.Shape.StyledPanel)
    panel.tables.addWidget(panel.atoms)
    panel.tables.addWidget(panel.log_table)
    panel._full_result_table_height = panel.tables.maximumHeight()
    table_layout.addWidget(panel.tables, 3)

    panel.explanation_card = QFrame()
    panel.explanation_card.setObjectName("resultExplanation")
    panel.explanation_card.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    explanation_layout = QVBoxLayout(panel.explanation_card)
    explanation_layout.setContentsMargins(12, 10, 12, 11)
    explanation_layout.setSpacing(5)
    explanation_layout.addWidget(_label(tr("Interpretation"), "resultExplanationTitle"))
    panel.explanation = _label(name="resultExplanationText")
    panel.explanation.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    explanation_layout.addWidget(panel.explanation)
    panel.explanation_card.hide()
    table_layout.addWidget(panel.explanation_card)

    panel.details = _label("", "foundationDetails")
    panel.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    panel.details.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    overview = QWidget()
    overview_layout = QVBoxLayout(overview)
    overview_layout.setContentsMargins(0, 0, 0, 0)
    overview_layout.setSpacing(0)
    panel.bond_length = _label(name="bondLength")
    panel.bond_length.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    panel.bond_length.hide()
    overview_layout.addWidget(panel.bond_length)
    overview_scroll = QScrollArea()
    overview_scroll.setWidgetResizable(True)
    overview_scroll.setWidget(panel.details)
    overview_layout.addWidget(overview_scroll, 1)
    panel.evidence = QPlainTextEdit()
    panel.evidence.setReadOnly(True)
    panel.inspector_tabs = QTabWidget()
    panel.inspector_tabs.setObjectName("resultInspector")
    panel.inspector_tabs.tabBar().setObjectName("resultInspectorTabs")
    panel.inspector_tabs.addTab(overview, tr("Overview"))
    panel.inspector_tabs.addTab(panel.evidence, tr("Source details"))
    inspector_frame = QFrame()
    inspector_frame.setObjectName("resultInspectorFrame")
    inspector_frame.setFrameShape(QFrame.Shape.StyledPanel)
    inspector_layout = QVBoxLayout(inspector_frame)
    inspector_layout.setContentsMargins(0, 0, 0, 0)
    inspector_layout.addWidget(panel.inspector_tabs)
    table_layout.addWidget(inspector_frame, 2)
    return right


def build_result_layout(panel):
    panel.setObjectName("foundationPanel")
    panel.setStyleSheet(typography.stylesheet(STYLE))

    layout = QVBoxLayout(panel)
    # Half a splitter gap at each outer edge keeps all three column
    # centers on the quarter, half, and three-quarter window positions.
    column_gap = 10
    layout.setContentsMargins(column_gap // 2, 14, column_gap // 2, 14)
    layout.setSpacing(10)
    _result_toolbar(panel, layout)
    splitter = QSplitter(Qt.Orientation.Horizontal)
    splitter.setChildrenCollapsible(False)
    splitter.setHandleWidth(column_gap)
    splitter.addWidget(_navigation_pane(panel))
    splitter.addWidget(_geometry_pane(panel))
    splitter.addWidget(_inspector_pane(panel))
    for index in range(splitter.count()):
        splitter.setStretchFactor(index, 1)
    # Sizes act as weights on subsequent resizes and when a pane is
    # hidden. Start above each pane's minimum so Qt keeps them equal.
    column_width = max(splitter.widget(i).minimumSizeHint().width() for i in range(splitter.count()))
    splitter.setSizes([column_width] * splitter.count())
    # If a manually narrowed workspace is too small for the three panes,
    # let their content scroll while the tab and its header keep fitting.
    panel.result_contents = QScrollArea()
    panel.result_contents.setFrameShape(QFrame.Shape.NoFrame)
    panel.result_contents.setWidgetResizable(True)
    panel.result_contents.setWidget(splitter)
    layout.addWidget(panel.result_contents, 1)
    panel.datasets.currentItemChanged.connect(panel._dataset_changed)
    panel.spectra.currentItemChanged.connect(panel._spectrum_changed)
    panel.log_table.doubleClicked.connect(panel._open_frequency_row)
    panel.log_table.horizontalScrollBar().rangeChanged.connect(panel._fit_result_table)
    panel.atoms.itemSelectionChanged.connect(panel._table_selected)
    panel.viewport.selection_changed.connect(panel._viewport_selected)
