"""Drawing controls and paired 2D and 3D views in the Design workspace."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QSplitter, QStackedWidget,
    QVBoxLayout, QWidget,
)

from orcaview.editing.rings import CARBON_RING_SIZES, HETEROCYCLES
from orcaview.gui import typography
from orcaview.gui.bond_button import BondButton
from orcaview.gui.bond_length_editor import BondLengthEditor
from orcaview.gui.design_canvas import DesignCanvas
from orcaview.gui.element_picker import ElementPicker
from orcaview.gui.numeric_fields import DecimalField
from orcaview.gui.polymer_view import PolymerView
from orcaview.gui.ring_button import RingTemplateButton
from orcaview.gui.view_icons import hydrogen_cursor
from orcaview.gui.viewport import MoleculeViewport
from orcaview.i18n import tr


def _section(title):
    label = QLabel(title)
    label.setObjectName("designSection")
    return label


def _button(layout, name, label, slot):
    button = QPushButton(label)
    button.setObjectName(name)
    button.clicked.connect(slot)
    layout.addWidget(button)
    return button


def _drawing_toolbar(panel, layout):
    tool_row = QWidget()
    tool_row.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
    toolbar = QHBoxLayout(tool_row)
    toolbar.setContentsMargins(0, 0, 0, 0)
    toolbar.setSpacing(4)
    layout.addWidget(tool_row)
    panel.canvas = DesignCanvas()
    panel._tools = QButtonGroup(panel)

    def tool(name, label, hint, mode, order=1):
        button = QPushButton(label)
        button.setObjectName(name)
        button.setCheckable(True)
        button.setToolTip(hint)
        button.setAccessibleName(hint)
        panel._tools.addButton(button)
        button.clicked.connect(lambda: panel._set_tool(mode, order))
        toolbar.addWidget(button)
        return button

    panel.select_tool = tool("designSelect", tr("Selection"), tr("Select or move atoms"), "select")
    panel.select_tool.setChecked(True)
    panel.atom_tool = tool("designAtom", tr("Atom"), tr("Add or replace an atom"), "atom")
    panel.element = ElementPicker()
    panel.element.setObjectName("designElement")
    panel.element.setAccessibleName(tr("Element to draw"))
    panel.element.activated.connect(panel._element_picked)
    toolbar.addWidget(panel.element)
    toolbar.addSpacing(6)
    for order in (1, 2, 3):
        button = BondButton(order, panel.element)
        panel._tools.addButton(button)
        button.activated.connect(panel._activate_bond)
        toolbar.addWidget(button)
    tool("designBond0", "⊘", tr("Remove bond"), "bond", 0)
    panel.ring_tool = RingTemplateButton(panel.element)
    panel.ring_tool.setObjectName("designRing")
    panel.ring_tool.setAccessibleName(tr("Ring templates"))
    panel._tools.addButton(panel.ring_tool)
    toolbar.addWidget(panel.ring_tool)
    panel.ring_menu = QMenu(panel.ring_tool)
    panel.ring_tool.setMenu(panel.ring_menu)
    panel._ring_size, panel._ring_name = 6, ""
    templates = QActionGroup(panel.ring_menu)
    carbon = [(size, "", tr("{size}-membered carbon ring", size=size)) for size in CARBON_RING_SIZES]
    aromatic = [(6, "benzene", tr("Benzene ring"))]
    aromatic.extend((len(elements), name, tr(name.capitalize())) for name, (elements, _) in HETEROCYCLES.items())
    for heading, choices in ((tr("Carbon rings"), carbon), (tr("Aromatic rings"), aromatic)):
        panel.ring_menu.addSection(heading)
        for size, name, label in choices:
            action = panel.ring_menu.addAction(label)
            action.setData((size, name))
            templates.addAction(action)
            action.setCheckable(True)
            if (size, name) == (panel._ring_size, panel._ring_name):
                action.setChecked(True)
                panel.ring_tool.setToolTip(f"{tr('Ring templates')} · {label}")
    panel.ring_menu.triggered.connect(panel._choose_ring)
    panel.hydrogens = tool("designAddHydrogens", "+H", tr("Click to add H to atoms one at a time. Double-click to fill missing H throughout the structure."), "hydrogen")
    panel.hydrogens.installEventFilter(panel)
    panel._hydrogen_cursor = hydrogen_cursor()
    panel._leave_hydrogens = QAction(panel)
    panel._leave_hydrogens.setShortcut(Qt.Key.Key_Escape)
    panel._leave_hydrogens.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    panel._leave_hydrogens.triggered.connect(panel.select_tool.click)
    panel.addAction(panel._leave_hydrogens)
    toolbar.addStretch()
    panel.undo_button = _button(toolbar, "designUndo", tr("Undo"), lambda: panel._history(True))
    panel.redo_button = _button(toolbar, "designRedo", tr("Redo"), lambda: panel._history(False))
    panel.delete_button = _button(toolbar, "designDelete", tr("Delete atoms"), panel._delete)
    _button(toolbar, "designNew", tr("Create a molecule"), panel.new_requested.emit)
    panel.protein_button = _button(toolbar, "designProtein", tr("Protein…"), lambda: panel._build_polymer("protein"))
    panel.dna_button = _button(toolbar, "designDNA", tr("DNA…"), lambda: panel._build_polymer("dna"))
    # Let the tallest translated label determine the row height, including the element picker.
    for i in range(toolbar.count()):
        widget = toolbar.itemAt(i).widget()
        if widget is not None:
            widget.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)
            widget.setSizePolicy(widget.sizePolicy().horizontalPolicy(), QSizePolicy.Policy.MinimumExpanding)
    for key, button in ((QKeySequence.StandardKey.Undo, panel.undo_button),
                        (QKeySequence.StandardKey.Redo, panel.redo_button)):
        action = QAction(panel)
        action.setShortcuts(QKeySequence.keyBindings(key))
        action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        action.triggered.connect(button.click)
        panel.addAction(action)


def _editor_panes(panel, layout):
    splitter = QSplitter(Qt.Orientation.Horizontal)
    splitter.setObjectName("designSplitter")
    splitter.setHandleWidth(1)
    splitter.setChildrenCollapsible(False)
    layout.addWidget(splitter, 1)
    sketch = QWidget()
    sketch_layout = QVBoxLayout(sketch)
    sketch_layout.setContentsMargins(0, 0, 4, 0)
    sketch_header = QHBoxLayout()
    sketch_layout.addLayout(sketch_header)
    panel.sketch_title = _section(tr("Molecular sketch"))
    sketch_header.addWidget(panel.sketch_title)
    sketch_header.addStretch()
    panel.polymer_display = QComboBox()
    panel.polymer_display.setObjectName("designPolymerDisplay")
    panel.polymer_display.setAccessibleName(tr("Polymer backbone"))
    panel.polymer_display.addItem(tr("Ribbon"), "ribbon")
    panel.polymer_display.addItem(tr("Cartoon"), "cartoon")
    panel.polymer_display.hide()
    sketch_header.addWidget(panel.polymer_display)
    panel.clean_2d = _button(sketch_header, "designClean2D", tr("Clean up 2D"),
                                 lambda: panel._start_structure_job("2D"))
    panel.fit_left = _button(sketch_header, "designFit", tr("Fit sketch"), panel._fit_left_view)
    panel.polymer_view = PolymerView()
    panel.left_views = QStackedWidget()
    panel.left_views.addWidget(panel.canvas)
    panel.left_views.addWidget(panel.polymer_view)
    panel.polymer_display.currentIndexChanged.connect(
        lambda: panel.polymer_view.set_style(panel.polymer_display.currentData()))
    sketch_layout.addWidget(panel.left_views, 1)
    splitter.addWidget(sketch)

    preview = QWidget()
    right = QVBoxLayout(preview)
    right.setContentsMargins(4, 0, 0, 0)
    preview_header = QHBoxLayout()
    right.addLayout(preview_header)
    preview_header.addWidget(_section(tr("3D preview")))
    preview_header.addStretch()
    panel.optimize_hbonds = _button(preview_header, "designOptimizeHBonds", tr("Optimize H-bonds…"),
                                        panel._choose_hbond_targets)
    panel.optimize_hbonds.setToolTip(tr("Relax the marked hydrogen bonds with distance and angle restraints."))
    panel.optimize_3d = _button(preview_header, "designOptimize3D", tr("Optimize 3D"),
                                     lambda: panel._start_structure_job("3D"))
    panel.optimize_3d.setToolTip(tr("Pre-optimize the 3D coordinates with an Open Babel force field and preserve the 2D sketch. You can undo this edit."))
    panel.viewport = MoleculeViewport(design_selection=True)
    panel.viewport.setObjectName("designViewport")
    panel.viewport.setMinimumSize(200, 180)
    right.addWidget(panel.viewport, 1)
    atom_row = QHBoxLayout()
    right.addLayout(atom_row)
    atom_row.addWidget(_section(tr("Atomic coordinates / Å")))
    panel.atom_choice = QComboBox()
    panel.atom_choice.setObjectName("designAtomChoice")
    panel.atom_choice.setAccessibleName(tr("Select an atom"))
    panel.atom_choice.setPlaceholderText(tr("Select an atom"))
    panel.atom_choice.activated.connect(lambda i: panel._select([i]))
    atom_row.addWidget(panel.atom_choice, 1)
    coords = QHBoxLayout()
    right.addLayout(coords)
    panel.coordinates = []
    for axis in "XYZ":
        field = DecimalField()
        field.setObjectName("design" + axis)
        field.setAccessibleName(axis + " (Å)")
        field.setRange(-1e12, 1e12)
        field.setDecimals(8)
        field.setSingleStep(0.1)
        field.setMinimumWidth(0)
        field.setSizePolicy(field.sizePolicy().Policy.Ignored, field.sizePolicy().Policy.Fixed)
        coords.addWidget(QLabel(axis))
        coords.addWidget(field, 1)
        panel.coordinates.append(field)
    panel.apply_button = _button(coords, "designApplyPosition", tr("Apply"), panel._apply_coordinates)
    panel.bond_length = BondLengthEditor()
    right.addWidget(panel.bond_length)
    panel.bond_length.apply_requested.connect(panel._execute)
    panel.bond_length.swap_requested.connect(lambda: panel._select(panel.canvas.selected[::-1]))
    splitter.addWidget(preview)
    splitter.setStretchFactor(0, 1)
    splitter.setStretchFactor(1, 1)
    # Equal weights above both pane minima also work before this tab is shown.
    splitter.setSizes([1000, 1000])
    panel._divider = splitter.handle(1)
    panel._divider.setToolTip(tr("Double-click to give both panes equal width"))
    panel._divider.installEventFilter(panel)


def _connect_views(panel):
    panel.canvas.atom_clicked.connect(panel._atom_clicked)
    panel.canvas.atom_shift_clicked.connect(panel._shift_select)
    panel.canvas.box_selected.connect(panel._box_select)
    panel.canvas.space_clicked.connect(panel._space_clicked)
    panel.canvas.bond_clicked.connect(panel._bond_clicked)
    panel.canvas.bond_to_space.connect(panel._extend_bond)
    panel.canvas.atom_moved.connect(panel._move_in_sketch)
    panel.canvas.fragment_moved.connect(lambda index, dx, dy: panel._move_fragment(index, dx, dy, 0., from_sketch=True))
    panel.canvas.fragment_rotated.connect(lambda index, degrees: panel._rotate_fragment(index, (0., 0., 1.), degrees,
                                                                                      from_sketch=True))
    panel.canvas.delete_requested.connect(panel._delete)
    panel.polymer_view.atom_clicked.connect(panel._atom_clicked)
    panel.polymer_view.atom_shift_clicked.connect(panel._shift_select)
    panel.polymer_view.delete_requested.connect(panel._delete)
    panel.viewport.orientation_changed.connect(panel.polymer_view.set_orientation)
    panel.viewport.selection_changed.connect(panel._select)
    panel.viewport.atom_targeted.connect(panel._atom_clicked)
    panel.viewport.bond_targeted.connect(panel._bond_clicked)
    panel.viewport.space_targeted.connect(panel._space_clicked)
    panel.viewport.fragment_moved.connect(panel._move_fragment)
    panel.viewport.fragment_rotated.connect(panel._rotate_fragment)
    panel.viewport.delete_requested.connect(panel._delete)
    for key, label, slot in ((QKeySequence.StandardKey.Copy, tr("Copy molecule"), panel._copy_molecule),
                             (QKeySequence.StandardKey.Paste, tr("Paste molecule"), panel._paste_molecule)):
        action = QAction(label, panel)
        action.setShortcuts(QKeySequence.keyBindings(key))
        action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        action.triggered.connect(slot)
        for widget in (panel.canvas, panel.polymer_view, panel.viewport, panel.select_tool, panel.atom_choice):
            widget.addAction(action)
    native = QKeySequence.SequenceFormat.NativeText
    shortcuts = tr("Copy molecule ({copy}) · Paste molecule ({paste})",
                   copy=QKeySequence(QKeySequence.StandardKey.Copy).toString(native),
                   paste=QKeySequence(QKeySequence.StandardKey.Paste).toString(native))
    panel.select_tool.setToolTip(panel.select_tool.toolTip() + "\n" + shortcuts)


def build_design_layout(panel):
    panel.setObjectName("designPanel")
    panel.setStyleSheet(typography.stylesheet("""
        QWidget#designPanel { background: #FAF7F2; }
        QWidget#designPanel QPushButton:checked { color: #7C354F; background: #F1E3E8; border-color: #AE7F8E; }
        QWidget#designPanel QLabel#designSection { color: #433B37; font-weight: $section_weight; }
        QWidget#designPanel QLabel#designHint { color: #70635F; }
        QWidget#designPanel QLabel#designProblems { color: #944A25; }
        QWidget#designPanel QSplitter::handle { background: #DDD5CB; }
    """))

    layout = QVBoxLayout(panel)
    layout.setContentsMargins(14, 10, 14, 10)
    layout.setSpacing(8)
    _drawing_toolbar(panel, layout)
    _editor_panes(panel, layout)
    panel.problems = QLabel()
    panel.problems.setObjectName("designProblems")
    panel.problems.setWordWrap(True)
    panel.problems.hide()
    layout.addWidget(panel.problems)
    panel.status = QLabel()
    panel.status.setObjectName("designHint")
    panel.status.setWordWrap(True)
    layout.addWidget(panel.status)
    _connect_views(panel)
