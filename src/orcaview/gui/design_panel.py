"""Molecular sketch and Cartesian editor for the active document."""

from PySide6.QtCore import QEvent, QSignalBlocker, QThreadPool, Qt, Signal, Slot
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QWidget

from orcaview.application.polymer_sketch import sketch_annotations
from orcaview.core.snapshots import SelectionContext
from orcaview.editing import EditorService
from orcaview.editing.diagnostics import design_diagnostics
from orcaview.editing.hydrogen_bonds import DEFAULT_ANGLE, DEFAULT_DISTANCE
from orcaview.gui.biopolymer_dialog import BiopolymerDialog
from orcaview.gui.design_edit_actions import DesignEditActions
from orcaview.gui.design_layout import build_design_layout
from orcaview.gui.numeric_fields import DecimalField
from orcaview.gui.structure_job import StructureJob
from orcaview.i18n import diagnostic_text, tr


class DesignPanel(DesignEditActions, QWidget):
    geometry_changed = Signal()
    new_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.editor = None
        self._structure_job = None
        self._bond_start = None
        build_design_layout(self)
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
            self._fit_left_view()

    def _fit_left_view(self):
        self.canvas.fit()
        self.polymer_view.fit()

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
                self._fit_left_view()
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
        if not base.atom_ids or (mode == "2D" and self.canvas.polymer_zoom):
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
            self._fit_left_view()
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
        cursor = Qt.CursorShape.ArrowCursor if mode == "select" else Qt.CursorShape.CrossCursor
        for view in (self.canvas, self.polymer_view, self.viewport):
            view.setCursor(self._hydrogen_cursor if targeting else cursor)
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
        polymer = self.canvas.polymer_zoom
        was_polymer = self.left_views.currentWidget() is self.polymer_view
        if polymer:
            self.polymer_view.set_structure(head.molecule, self.canvas.polymer_roles, self.canvas._strands,
                                            self.canvas._chain_colors, self.canvas._ordinary_bonds,
                                            self.viewport.orientation_matrix(),
                                            fit=fit or not was_polymer)
        elif was_polymer:
            self.polymer_view.clear()
        self.left_views.setCurrentWidget(self.polymer_view if polymer else self.canvas)
        self.polymer_display.setVisible(polymer)
        self.sketch_title.setText(tr("Polymer backbone") if polymer else tr("Molecular sketch"))
        self.fit_left.setText(tr("Fit view") if polymer else tr("Fit sketch"))
        self.clean_2d.setToolTip(tr("Use Optimize 3D to change the polymer geometry.") if polymer else tr(
            "Regularize bond lengths, angles and rings in the 2D drawing. Only the sketch is updated. You can undo this edit."))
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
        # The sketch also holds the selection used by the editing actions.
        self.canvas.selected = self.polymer_view.selected = selected
        self.viewport.selected = selected.copy()
        self.left_views.currentWidget().update()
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
        can_optimize = ready and len(head.atom_ids) > 1
        self.clean_2d.setEnabled(can_optimize and not self.canvas.polymer_zoom)
        self.optimize_3d.setEnabled(can_optimize)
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
