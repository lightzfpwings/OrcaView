"""Molecular sketch and Cartesian editor for the active document."""

from PySide6.QtCore import QEvent, QSignalBlocker, QThreadPool, Qt, Signal, Slot
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QMenu,
                               QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget)

from orcaview.application.polymer_sketch import sketch_annotations
from orcaview.core.models import Atom
from orcaview.core.snapshots import SelectionContext
from orcaview.editing import (AddAtoms, AddHydrogen, AttachAtom, DeleteAtoms, EditorService, GenerateBiopolymer, GeometryEditCommand,
                              InsertRing, MoveAtom, MoveSketchAtom, ReplaceElement, SetBond, RotateFragment, TranslateFragment)
from orcaview.editing.diagnostics import design_diagnostics
from orcaview.editing.hydrogen_bonds import DEFAULT_ANGLE, DEFAULT_DISTANCE
from orcaview.editing.rings import CARBON_RING_SIZES, HETEROCYCLES
from orcaview.gui import typography
from orcaview.gui.numeric_fields import DecimalField
from orcaview.gui.biopolymer_dialog import BiopolymerDialog
from orcaview.gui.bond_button import BondButton
from orcaview.gui.design_canvas import DesignCanvas
from orcaview.gui.bond_length_editor import BondLengthEditor
from orcaview.gui.element_picker import ElementPicker
from orcaview.gui.fragment_clipboard import copy_fragment, read_fragment
from orcaview.gui.ring_button import RingTemplateButton
from orcaview.gui.structure_job import StructureJob
from orcaview.gui.view_icons import hydrogen_cursor
from orcaview.gui.viewport import MoleculeViewport
from orcaview.i18n import diagnostic_text, tr


class DesignPanel(QWidget):
    geometry_changed = Signal()
    new_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("designPanel")
        self.setStyleSheet(typography.stylesheet("""
            QWidget#designPanel { background: #FAF7F2; }
            QWidget#designPanel QPushButton:checked { color: #7C354F; background: #F1E3E8; border-color: #AE7F8E; }
            QWidget#designPanel QLabel#designSection { color: #433B37; font-weight: $section_weight; }
            QWidget#designPanel QLabel#designHint { color: #70635F; }
            QWidget#designPanel QLabel#designProblems { color: #944A25; }
            QWidget#designPanel QSplitter::handle { background: #DDD5CB; }
        """))
        self.editor = None
        self._structure_job = None
        self._bond_start = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        tool_row = QWidget()
        tool_row.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        toolbar = QHBoxLayout(tool_row)
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(4)
        layout.addWidget(tool_row)
        self.canvas = DesignCanvas()
        self._tools = QButtonGroup(self)

        def tool(name, label, hint, mode, order=1):
            button = QPushButton(label)
            button.setObjectName(name)
            button.setCheckable(True)
            button.setToolTip(hint)
            button.setAccessibleName(hint)
            self._tools.addButton(button)
            button.clicked.connect(lambda: self._set_tool(mode, order))
            toolbar.addWidget(button)
            return button

        self.select_tool = tool("designSelect", tr("Selection"), tr("Select or move atoms"), "select")
        self.select_tool.setChecked(True)
        self.atom_tool = tool("designAtom", tr("Atom"), tr("Add or replace an atom"), "atom")
        self.element = ElementPicker()
        self.element.setObjectName("designElement")
        self.element.setAccessibleName(tr("Element to draw"))
        self.element.activated.connect(self._element_picked)
        toolbar.addWidget(self.element)
        toolbar.addSpacing(6)
        for order in (1, 2, 3):
            button = BondButton(order, self.element)
            self._tools.addButton(button)
            button.activated.connect(self._activate_bond)
            toolbar.addWidget(button)
        tool("designBond0", "⊘", tr("Remove bond"), "bond", 0)
        self.ring_tool = RingTemplateButton(self.element)
        self.ring_tool.setObjectName("designRing")
        self.ring_tool.setAccessibleName(tr("Ring templates"))
        self._tools.addButton(self.ring_tool)
        toolbar.addWidget(self.ring_tool)
        self.ring_menu = QMenu(self.ring_tool)
        self.ring_tool.setMenu(self.ring_menu)
        self._ring_size, self._ring_name = 6, ""
        templates = QActionGroup(self.ring_menu)
        carbon = [(size, "", tr("{size}-membered carbon ring", size=size)) for size in CARBON_RING_SIZES]
        aromatic = [(6, "benzene", tr("Benzene ring"))]
        aromatic.extend((len(elements), name, tr(name.capitalize())) for name, (elements, _) in HETEROCYCLES.items())
        for heading, choices in ((tr("Carbon rings"), carbon), (tr("Aromatic rings"), aromatic)):
            self.ring_menu.addSection(heading)
            for size, name, label in choices:
                action = self.ring_menu.addAction(label)
                action.setData((size, name))
                templates.addAction(action)
                action.setCheckable(True)
                if (size, name) == (self._ring_size, self._ring_name):
                    action.setChecked(True)
                    self.ring_tool.setToolTip(f"{tr('Ring templates')} · {label}")
        self.ring_menu.triggered.connect(self._choose_ring)
        self.hydrogens = tool("designAddHydrogens", "+H", tr("Click to add H to atoms one at a time. Double-click to fill missing H throughout the structure."), "hydrogen")
        self.hydrogens.installEventFilter(self)
        self._hydrogen_cursor = hydrogen_cursor()
        self._leave_hydrogens = QAction(self)
        self._leave_hydrogens.setShortcut(Qt.Key.Key_Escape)
        self._leave_hydrogens.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._leave_hydrogens.triggered.connect(self.select_tool.click)
        self.addAction(self._leave_hydrogens)
        toolbar.addStretch()
        self.undo_button = self._button(toolbar, "designUndo", tr("Undo"), lambda: self._history(True))
        self.redo_button = self._button(toolbar, "designRedo", tr("Redo"), lambda: self._history(False))
        self.delete_button = self._button(toolbar, "designDelete", tr("Delete atoms"), self._delete)
        self._button(toolbar, "designNew", tr("Create a molecule"), self.new_requested.emit)
        self.protein_button = self._button(toolbar, "designProtein", tr("Protein…"), lambda: self._build_polymer("protein"))
        self.dna_button = self._button(toolbar, "designDNA", tr("DNA…"), lambda: self._build_polymer("dna"))
        # Let the tallest translated label determine the row height, including the element picker.
        for i in range(toolbar.count()):
            widget = toolbar.itemAt(i).widget()
            if widget is not None:
                widget.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)
                widget.setSizePolicy(widget.sizePolicy().horizontalPolicy(), QSizePolicy.Policy.MinimumExpanding)
        for key, button in ((QKeySequence.StandardKey.Undo, self.undo_button),
                            (QKeySequence.StandardKey.Redo, self.redo_button)):
            action = QAction(self)
            action.setShortcuts(QKeySequence.keyBindings(key))
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            action.triggered.connect(button.click)
            self.addAction(action)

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
        sketch_header.addWidget(self._section(tr("Molecular sketch")))
        sketch_header.addStretch()
        self.clean_2d = self._button(sketch_header, "designClean2D", tr("Clean up 2D"),
                                     lambda: self._start_structure_job("2D"))
        self.clean_2d.setToolTip(tr("Regularize bond lengths, angles and rings in the 2D drawing. Only the sketch is updated. You can undo this edit."))
        self._button(sketch_header, "designFit", tr("Fit sketch"), self.canvas.fit)
        sketch_layout.addWidget(self.canvas, 1)
        splitter.addWidget(sketch)

        preview = QWidget()
        right = QVBoxLayout(preview)
        right.setContentsMargins(4, 0, 0, 0)
        preview_header = QHBoxLayout()
        right.addLayout(preview_header)
        preview_header.addWidget(self._section(tr("3D preview")))
        preview_header.addStretch()
        self.optimize_hbonds = self._button(preview_header, "designOptimizeHBonds", tr("Optimize H-bonds…"),
                                            self._choose_hbond_targets)
        self.optimize_hbonds.setToolTip(tr("Relax the marked hydrogen bonds with distance and angle restraints."))
        self.optimize_3d = self._button(preview_header, "designOptimize3D", tr("Optimize 3D"),
                                         lambda: self._start_structure_job("3D"))
        self.optimize_3d.setToolTip(tr("Pre-optimize the 3D coordinates with an Open Babel force field and preserve the 2D sketch. You can undo this edit."))
        self.viewport = MoleculeViewport(design_selection=True)
        self.viewport.setObjectName("designViewport")
        self.viewport.setMinimumSize(200, 180)
        right.addWidget(self.viewport, 1)
        atom_row = QHBoxLayout()
        right.addLayout(atom_row)
        atom_row.addWidget(self._section(tr("Atomic coordinates / Å")))
        self.atom_choice = QComboBox()
        self.atom_choice.setObjectName("designAtomChoice")
        self.atom_choice.setAccessibleName(tr("Select an atom"))
        self.atom_choice.setPlaceholderText(tr("Select an atom"))
        self.atom_choice.activated.connect(lambda i: self._select([i]))
        atom_row.addWidget(self.atom_choice, 1)
        coords = QHBoxLayout()
        right.addLayout(coords)
        self.coordinates = []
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
            self.coordinates.append(field)
        self.apply_button = self._button(coords, "designApplyPosition", tr("Apply"), self._apply_coordinates)
        self.bond_length = BondLengthEditor()
        right.addWidget(self.bond_length)
        self.bond_length.apply_requested.connect(self._execute)
        self.bond_length.swap_requested.connect(lambda: self._select(self.canvas.selected[::-1]))
        splitter.addWidget(preview)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        # Equal weights above both pane minima also work before this tab is shown.
        splitter.setSizes([1000, 1000])
        self._divider = splitter.handle(1)
        self._divider.setToolTip(tr("Double-click to give both panes equal width"))
        self._divider.installEventFilter(self)

        self.problems = QLabel()
        self.problems.setObjectName("designProblems")
        self.problems.setWordWrap(True)
        self.problems.hide()
        layout.addWidget(self.problems)
        self.status = QLabel()
        self.status.setObjectName("designHint")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.canvas.atom_clicked.connect(self._atom_clicked)
        self.canvas.atom_shift_clicked.connect(self._shift_select)
        self.canvas.box_selected.connect(self._box_select)
        self.canvas.space_clicked.connect(self._space_clicked)
        self.canvas.bond_clicked.connect(self._bond_clicked)
        self.canvas.bond_to_space.connect(self._extend_bond)
        self.canvas.atom_moved.connect(self._move_in_sketch)
        self.canvas.fragment_moved.connect(lambda index, dx, dy: self._move_fragment(index, dx, dy, 0., from_sketch=True))
        self.canvas.fragment_rotated.connect(lambda index, degrees: self._rotate_fragment(index, (0., 0., 1.), degrees,
                                                                                          from_sketch=True))
        self.canvas.delete_requested.connect(self._delete)
        self.viewport.selection_changed.connect(self._select)
        self.viewport.atom_targeted.connect(self._atom_clicked)
        self.viewport.bond_targeted.connect(self._bond_clicked)
        self.viewport.space_targeted.connect(self._space_clicked)
        self.viewport.fragment_moved.connect(self._move_fragment)
        self.viewport.fragment_rotated.connect(self._rotate_fragment)
        self.viewport.delete_requested.connect(self._delete)
        for key, label, slot in ((QKeySequence.StandardKey.Copy, tr("Copy molecule"), self._copy_molecule),
                                 (QKeySequence.StandardKey.Paste, tr("Paste molecule"), self._paste_molecule)):
            action = QAction(label, self)
            action.setShortcuts(QKeySequence.keyBindings(key))
            action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
            action.triggered.connect(slot)
            for widget in (self.canvas, self.viewport, self.select_tool, self.atom_choice):
                widget.addAction(action)
        native = QKeySequence.SequenceFormat.NativeText
        shortcuts = tr("Copy molecule ({copy}) · Paste molecule ({paste})",
                       copy=QKeySequence(QKeySequence.StandardKey.Copy).toString(native),
                       paste=QKeySequence(QKeySequence.StandardKey.Paste).toString(native))
        self.select_tool.setToolTip(self.select_tool.toolTip() + "\n" + shortcuts)
        self._set_tool("select")
        self._sync_selection()

    def eventFilter(self, watched, event):
        if (watched is self.hydrogens and event.type() == QEvent.Type.MouseButtonDblClick
                and event.button() == Qt.MouseButton.LeftButton):
            self.hydrogens.setChecked(True)
            self._set_tool("hydrogen")
            self._start_structure_job("H")
            event.accept()
            return True
        if (event.type() == QEvent.Type.MouseButtonDblClick and watched is self._divider
                and event.button() == Qt.MouseButton.LeftButton):
            splitter = watched.splitter()
            width = splitter.contentsRect().width()
            splitter.setSizes([width, width])
            event.accept()
            return True
        return super().eventFilter(watched, event)

    @staticmethod
    def _section(title):
        label = QLabel(title)
        label.setObjectName("designSection")
        return label

    @staticmethod
    def _button(layout, name, label, slot):
        button = QPushButton(label)
        button.setObjectName(name)
        button.clicked.connect(slot)
        layout.addWidget(button)
        return button

    def set_document(self, document):
        if self.editor is not None and self.editor.document is document:
            if self.editor.expected == document.head.ref:
                return
            self.editor.reset_to_head()
            self._refresh()
        else:
            self._structure_job = None
            self.editor = EditorService(document)
            self._refresh(fit=True)

    def use_result_geometry(self, source_ref):
        result = self.editor.use_result_geometry(source_ref)
        if result is not None:
            self._edited()
            self.canvas.fit()

    def discard_pending_job(self):
        self._structure_job = None

    def _build_polymer(self, polymer):
        if self.editor is None or self._structure_job is not None:
            return
        self.set_document(self.editor.document)
        base = self.editor.document.head
        dialog = BiopolymerDialog(polymer, base, self)
        try:
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            if self.editor.document.head.ref != base.ref:
                self.status.setText(tr("The structure has changed. Run the operation again."))
                return
            if self._commit(dialog.command) is not None:
                self.select_tool.click()
                self.canvas.fit()
                self.viewport.fit()
        finally:
            dialog.deleteLater()

    def _choose_hbond_targets(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Optimize H-bonds…"))
        form = QFormLayout(dialog)
        form.addRow(QLabel(tr("Targets apply to all marked hydrogen bonds.")))
        distance = DecimalField()
        distance.setRange(.50, 5.)
        distance.setSingleStep(.05)
        distance.setValue(DEFAULT_DISTANCE)
        distance.setSuffix(" Å")
        form.addRow(tr("H···A distance"), distance)
        angle = DecimalField()
        angle.setRange(90., 180.)
        angle.setDecimals(1)
        angle.setValue(DEFAULT_ANGLE)
        angle.setSuffix("°")
        form.addRow(tr("D–H···A angle"), angle)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._start_structure_job("HB", distance=distance.value(), angle=angle.value())

    def _start_structure_job(self, mode, **options):
        if self._structure_job is not None or self.editor is None:
            return
        self.set_document(self.editor.document)
        base = self.editor.document.head
        if not base.atom_ids:
            return
        job = StructureJob(base, mode, **options)
        self._structure_job = job
        job.completion.finished.connect(self._finish_structure_job)
        self._sync_selection()
        self.status.setText(tr("Filling missing hydrogens…") if mode == "H" else tr("Optimizing structure…"))
        QThreadPool.globalInstance().start(job)

    @Slot(object, object, str)
    def _finish_structure_job(self, job, command, error):
        if job is not self._structure_job:
            return
        self._structure_job = None
        self.set_document(self.editor.document)
        self._sync_selection()
        if job.snapshot.ref != self.editor.document.head.ref:
            self.status.setText(tr("The structure has changed. Run the operation again."))
            return
        if command is None:
            self.status.setText(diagnostic_text(error))
            return
        if job.mode == "2D" and job.snapshot.sketch_xy == command.operation.xy:
            self.status.setText(tr("The 2D sketch is already tidy."))
            return
        result = self._commit(command)
        if result is None:
            return
        if job.mode in ("H", "2D"):
            self.canvas.fit()
        if job.mode == "H":
            self.status.setText(tr("Hydrogen atoms added: {count}.", count=len(command.operation.attachments)))
        elif job.mode == "2D":
            self.status.setText(tr("2D layout complete."))
        elif job.mode == "HB":
            self.status.setText(tr("Hydrogen bonds pre-optimized with {method}.", method=command.operation.method))
        else:
            self.status.setText(tr("3D structure pre-optimized with {method}.", method=command.operation.method))

    def _element_picked(self):
        if self.canvas.tool != "bond" or self.canvas.bond_order == 0:
            self.atom_tool.click()

    def _activate_bond(self, order, style):
        self._set_tool("bond", order, style)

    def _set_tool(self, mode, order=1, style="plain"):
        self.canvas.cancel_gesture()
        self.canvas.tool = mode
        self.canvas.bond_order = order
        self.canvas.bond_style = style
        self._bond_start = None
        targeting = mode == "hydrogen"
        self._leave_hydrogens.setEnabled(targeting)
        self.viewport.set_design_tool(mode)
        if targeting:
            self.canvas.setCursor(self._hydrogen_cursor)
            self.viewport.setCursor(self._hydrogen_cursor)
        else:
            self.canvas.setCursor(Qt.CursorShape.ArrowCursor if mode == "select" else Qt.CursorShape.CrossCursor)
            self.viewport.setCursor(self.canvas.cursor())
        self._show_hint()

    def _choose_ring(self, action):
        self._ring_size, self._ring_name = action.data()
        self.ring_tool.setToolTip(f"{tr('Ring templates')} · {action.text()}")
        self.ring_tool.setChecked(True)
        self._set_tool("ring")

    def _show_hint(self):
        if self.canvas.molecule is not None and not self.canvas.molecule.atoms:
            text = tr("Choose the atom tool or a ring template, then click the canvas to start drawing.")
        elif self.canvas.tool == "select":
            text = tr("Select a molecule. Hold Alt/Option and drag with the left button to rotate it or the right button to move it.")
        elif self.canvas.tool == "atom":
            text = tr("Click empty space to add an atom, or click an atom to change its element.")
        elif self.canvas.tool == "hydrogen":
            text = tr("Click an atom in either view to attach one H. Keep clicking to add more, or press Esc to exit.")
        elif self.canvas.tool == "ring":
            text = tr("Click the starting carbon to build a ring through it, another atom to attach a ring, or empty space to place a separate ring.")
        elif self._bond_start is not None:
            text = tr("Click the second atom.")
        elif self.canvas.bond_style == "hydrogen_bond" and self.canvas.bond_order:
            text = tr("Click an explicit H and its acceptor to mark a hydrogen bond.")
        elif self.canvas.bond_order:
            text = tr("Click a bond to change it, or click two atoms to connect them. In 2D, drag from an atom to extend the molecule.")
        else:
            text = tr("Click two atoms in order, or click an existing bond.")
        self.status.setText(text)

    def _refresh(self, *, fit=False, keep_projection=False):
        head = self.editor.document.head
        self._bond_start = None
        roles, links = sketch_annotations(self.editor.document, head)
        self.canvas.set_molecule(head.sketch_molecule(), fit=fit, independent_sketch=head.sketch_xy is not None,
                                 polymer_roles=roles, backbone_links=links)
        if not head.atom_ids and self.canvas.tool == "hydrogen":
            self.select_tool.click()
        if fit or self.viewport.molecule != head.molecule or self.viewport.polymer_zoom != self.canvas.polymer_zoom:
            with QSignalBlocker(self.viewport):
                self.viewport.set_molecule(head.molecule, keep_view=not fit, keep_projection=keep_projection,
                                           polymer_zoom=self.canvas.polymer_zoom)
        else:
            # A new revision can retain the geometry but change the sketch or atom IDs.
            self.viewport.set_design_tool(self.canvas.tool)
        with QSignalBlocker(self.atom_choice):
            self.atom_choice.clear()
            self.atom_choice.addItems([f"{atom.element}{i}" for i, atom in enumerate(head.molecule.atoms, 1)])
        problems = [diagnostic_text(issue) for issue in design_diagnostics(head.molecule)]
        shown = "\n".join(problems[:2])
        self.problems.setText(shown + (" …" if len(problems) > 2 else ""))
        self.problems.setToolTip("\n".join(problems))
        self.problems.setVisible(bool(problems))
        self._sync_selection()
        self._show_hint()

    def _select(self, indices):
        if self.editor is None:
            return
        head = self.editor.document.head
        ids = tuple(head.atom_ids[i] for i in indices)
        self.editor.set_selection(SelectionContext(head.ref, ids))
        self._sync_selection()

    def _sync_selection(self):
        selected = []
        head = None
        if self.editor is not None:
            head = self.editor.document.head
            selected = list(self.editor.selection.indices(head))
        self.canvas.selected = selected
        self.viewport.selected = selected.copy()
        self.canvas.update()
        self.viewport.update()
        self.atom_choice.setCurrentIndex(selected[0] if len(selected) == 1 else -1)
        has_atoms = self.atom_choice.count() > 0
        self.atom_choice.setEnabled(has_atoms)
        if len(selected) == 1:
            atom = head.molecule.atoms[selected[0]]
            for field, value in zip(self.coordinates, (atom.x, atom.y, atom.z)):
                field.setValue(value)
            self._displayed_xyz = tuple(field.value() for field in self.coordinates)
        else:
            for field in self.coordinates:
                field.clear()
        for field in [*self.coordinates, self.apply_button]:
            field.setEnabled(len(selected) == 1)
        self.delete_button.setEnabled(bool(selected))
        self.undo_button.setEnabled(self.editor is not None and self.editor.can_undo)
        self.redo_button.setEnabled(self.editor is not None and self.editor.can_redo)
        ready = head is not None and self._structure_job is None
        self.protein_button.setEnabled(ready)
        self.dna_button.setEnabled(ready)
        self.hydrogens.setEnabled(has_atoms)
        self.clean_2d.setEnabled(ready and len(head.atom_ids) > 1)
        self.optimize_3d.setEnabled(ready and len(head.atom_ids) > 1)
        has_contacts = head is not None and any(b.style == "hydrogen_bond" for b in head.molecule.bonds)
        self.optimize_hbonds.setVisible(has_contacts)
        self.optimize_hbonds.setEnabled(ready and has_contacts)
        self.bond_length.set_selection(head, selected, bonds=self.viewport.bonds)

    def _shift_select(self, index):
        selected = self.canvas.selected
        if index in selected:
            self._select([i for i in selected if i != index])
        else:
            self._select(selected + [index])

    def _box_select(self, indices, additive):
        if additive:
            indices = list(dict.fromkeys([*self.canvas.selected, *indices]))
        self._select(indices)

    def _copy_molecule(self):
        if self.editor is None:
            return
        head = self.editor.document.head
        try:
            mime, count = copy_fragment(head, self.editor.selection.indices(head), self.canvas.polymer_roles,
                                        self.canvas.backbone_links)
        except ValueError as exc:
            self.status.setText(diagnostic_text(exc))
            return
        QApplication.clipboard().setMimeData(mime)
        self.status.setText(tr("Copied {count} atoms.", count=count))

    def _paste_molecule(self):
        if self.editor is None:
            return
        try:
            fragment = read_fragment(QApplication.clipboard().mimeData())
        except ValueError as exc:
            self.status.setText(diagnostic_text(exc))
            return
        if self._execute(fragment) is not None:
            self.canvas.fit()

    def _execute(self, operation):
        return self._commit(GeometryEditCommand(self.editor.expected, operation))

    def _commit(self, command):
        try:
            result = self.editor.commit(self.editor.preview(command))
        except ValueError as exc:
            self.status.setText(diagnostic_text(exc))
            return
        self._edited(keep_projection=isinstance(command.operation, (TranslateFragment, RotateFragment)))
        return result

    def _edited(self, *, keep_projection=False):
        self._refresh(keep_projection=keep_projection)
        self.geometry_changed.emit()

    def _history(self, undo):
        was_empty = not self.editor.document.head.atom_ids
        try:
            if undo:
                self.editor.undo()
                entry = self.editor.redo_entries[-1]
            else:
                self.editor.redo()
                entry = self.editor.undo_entries[-1]
        except ValueError as exc:
            self.status.setText(diagnostic_text(exc))
            return
        self._edited(keep_projection=isinstance(entry.command.operation, (TranslateFragment, RotateFragment)))
        if was_empty or isinstance(entry.command.operation, GenerateBiopolymer):
            self.canvas.fit()
        if isinstance(entry.command.operation, GenerateBiopolymer):
            self.viewport.fit()

    def _space_clicked(self, x, y, z):
        if self.canvas.tool == "ring":
            self._insert_ring(center=(x, y, z))
        elif self.canvas.tool == "atom":
            result = self._execute(AddAtoms((Atom(self.element.currentText(), x, y, z),)))
            if result is not None:
                self._select([len(result.snapshot.atom_ids) - 1])
        else:
            self._bond_start = None
            self._select([])
            self._show_hint()

    def _atom_clicked(self, index):
        head = self.editor.document.head
        atom_id = head.atom_ids[index]
        if self.canvas.tool == "ring":
            self._insert_ring(anchor_id=atom_id)
            return
        if self.canvas.tool == "bond" and self._bond_start is not None and self._bond_start != atom_id:
            self._bond_clicked(head.index_of(self._bond_start), index)
            return
        self._select([index])
        if self.canvas.tool == "hydrogen":
            self._execute(AddHydrogen(atom_id))
            self.layout().activate()
        elif self.canvas.tool == "atom":
            element = self.element.currentText()
            if head.molecule.atoms[index].element != element:
                self._execute(ReplaceElement(atom_id, element))
        elif self.canvas.tool == "bond":
            self._bond_start = atom_id
            self._show_hint()

    def _bond_clicked(self, first, second):
        head = self.editor.document.head
        self._bond_start = None
        self._select([first, second])
        if self.canvas.tool == "bond":
            self._execute(SetBond(head.atom_ids[first], head.atom_ids[second], self.canvas.bond_order, self.canvas.bond_style))

    def _extend_bond(self, index, x, y, z):
        if self.canvas.bond_style == "hydrogen_bond":
            self._bond_start = None
            self._show_hint()
            return
        head = self.editor.document.head
        if head.sketch_xy is not None:
            anchor = head.molecule.atoms[index]
            sx, sy = head.sketch_xy[index]
            x, y = anchor.x + (x - sx), anchor.y + (y - sy)
        atom = Atom(self.element.currentText(), x, y, z)
        self._select([index])
        result = self._execute(AttachAtom(head.atom_ids[index], atom, self.canvas.bond_order, self.canvas.bond_style))
        if result is not None:
            self._select([len(result.snapshot.atom_ids) - 1])

    def _insert_ring(self, *, center=None, anchor_id=None):
        benzene = self._ring_name == "benzene"
        heterocycle = self._ring_name if self._ring_name in HETEROCYCLES else None
        operation = InsertRing(self._ring_size, benzene, "XY", center, anchor_id, heterocycle)
        result = self._execute(operation)
        if result is not None:
            visible = self.canvas.rect().adjusted(15, 15, -15, -15)
            if any(not visible.contains(self.canvas.atom_position(i).toPoint()) for i in result.mapping.added_indices):
                self.canvas.fit()
            self._select([len(result.snapshot.atom_ids) - self._ring_size])

    def _move_in_sketch(self, index, x, y, z):
        self._select([index])
        head = self.editor.document.head
        atom_id = head.atom_ids[index]
        if head.sketch_xy is None:
            self._execute(MoveAtom(atom_id, x, y, z))
        else:
            self._execute(MoveSketchAtom(atom_id, x, y))

    def _move_fragment(self, index, dx, dy, dz, *, from_sketch=False):
        atom_id = self.editor.document.resolve(self.editor.expected).atom_ids[index]
        self._execute(TranslateFragment(atom_id, dx, dy, dz, move_sketch=from_sketch))

    def _rotate_fragment(self, index, axis, degrees, *, from_sketch=False):
        atom_id = self.editor.document.resolve(self.editor.expected).atom_ids[index]
        self._execute(RotateFragment(atom_id, axis, degrees, move_sketch=from_sketch))

    def _apply_coordinates(self):
        index = self.atom_choice.currentIndex()
        if index < 0:
            return
        atom = self.editor.document.head.molecule.atoms[index]
        xyz = []
        for axis, field, displayed in zip("xyz", self.coordinates, self._displayed_xyz):
            original = getattr(atom, axis)
            # Keep the original full precision in fields the user did not change.
            xyz.append(original if field.value() == displayed else field.value())
        self._execute(MoveAtom(self.editor.document.head.atom_ids[index], *xyz))

    def _delete(self):
        if self.delete_button.isEnabled():
            self._execute(DeleteAtoms(self.editor.selection.atom_ids))
