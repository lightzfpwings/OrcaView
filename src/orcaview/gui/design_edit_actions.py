"""Apply drawing gestures, fragment operations and history commands to the active editor."""

from PySide6.QtWidgets import QApplication

from orcaview.core.models import Atom
from orcaview.editing import (
    AddAtoms, AddHydrogen, AttachAtom, DeleteAtoms, GenerateBiopolymer, GeometryEditCommand, InsertRing,
    MoveAtom, MoveSketchAtom, ReplaceElement, SetBond, RotateFragment, TranslateFragment,
)
from orcaview.editing.rings import HETEROCYCLES
from orcaview.gui.fragment_clipboard import copy_fragment, read_fragment
from orcaview.i18n import diagnostic_text, tr


class DesignEditActions:
    """Translate design gestures into document edits."""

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
            self._fit_left_view()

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
            self._fit_left_view()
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
