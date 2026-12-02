"""Preview/CAS publication and an in-memory undo stack on M1's public API."""

from dataclasses import asdict, dataclass
import json
from threading import RLock
from typing import Optional, Tuple

from orcaview.application.document import MoleculeDocument, StaleRevisionError
from orcaview.application.polymer_sketch import sketch_annotations
from orcaview.core._validation import Versioned, identifiers, require_tuple
from orcaview.core.models import Molecule
from orcaview.core.provenance import Provenance, new_id
from orcaview.core.snapshots import GeometryRef, GeometrySnapshot, SelectionContext, SketchCoordinates, validate_sketch_xy

from .commands import (
    GeometryEditCommand, InsertFragment, MoveSketchAtom, SetSketchLayout, GenerateBiopolymer,
    UseResultGeometry,
)

from .geometry_edits import _apply, _edit_sketch


class EditStateError(ValueError):
    """The requested transition is not valid for this editor's pending/history state."""


class _UnchangedEdit(ValueError):
    """A preview reproduced the current geometry and atom identities."""


@dataclass(frozen=True)
class AtomMapping(Versioned):
    """ID-based row maps. None in a preview marks an atom not yet assigned an ID."""

    source_ids: Tuple[str, ...]
    target_ids: Tuple[Optional[str], ...]

    def __post_init__(self):
        identifiers(self.source_ids, "Source atom ID")
        require_tuple(self.target_ids, "Target atom mapping")
        identifiers(tuple(i for i in self.target_ids if i is not None), "Target atom ID")

    @property
    def source_to_target(self) -> Tuple[Optional[int], ...]:
        lookup = {atom_id: i for i, atom_id in enumerate(self.target_ids) if atom_id is not None}
        return tuple(lookup.get(atom_id) for atom_id in self.source_ids)

    @property
    def target_to_source(self) -> Tuple[Optional[int], ...]:
        lookup = {atom_id: i for i, atom_id in enumerate(self.source_ids)}
        return tuple(lookup.get(atom_id) for atom_id in self.target_ids)

    @property
    def removed_ids(self) -> Tuple[str, ...]:
        active = set(self.target_ids)
        return tuple(i for i in self.source_ids if i not in active)

    @property
    def added_indices(self) -> Tuple[int, ...]:
        old = set(self.source_ids)
        return tuple(i for i, atom_id in enumerate(self.target_ids) if atom_id not in old)


@dataclass(frozen=True)
class EditPreview(Versioned):
    preview_id: str
    command: GeometryEditCommand
    before: GeometrySnapshot
    molecule: Molecule
    mapping: AtomMapping
    selection_before: SelectionContext
    selection_after_ids: Tuple[str, ...]
    electronic_state_error: Optional[str]
    sketch_xy: Optional[SketchCoordinates] = None


@dataclass(frozen=True)
class EditHistoryEntry(Versioned):
    command: GeometryEditCommand
    before: GeometrySnapshot
    after: GeometrySnapshot
    selection_before: SelectionContext
    selection_after: SelectionContext


@dataclass(frozen=True)
class EditResult(Versioned):
    snapshot: GeometrySnapshot
    mapping: AtomMapping
    selection: SelectionContext
    action: str
    electronic_state_error: Optional[str]


def _state_error(molecule: Molecule) -> Optional[str]:
    if not molecule.atoms:
        return None
    try:
        molecule.validate()
    except ValueError as exc:
        return str(exc)
    return None


class EditorService:
    """One document's edit history, independent of the display and Qt.

    Preview objects are single-use capabilities of this service instance. New
    IDs are assigned by M1 only on commit. Undo/redo append whole historical
    revisions through history-restore/1; they never rewrite old snapshots.
    External head changes require an explicit reset_to_head, which discards
    this service's pending preview and undo/redo stacks.
    """

    contract_version = 1

    def __init__(self, document: MoleculeDocument, selection: Optional[SelectionContext] = None):
        if not isinstance(document, MoleculeDocument):
            raise ValueError("The editor requires a MoleculeDocument")
        base = document.head
        selection = SelectionContext(base.ref, ()) if selection is None else selection
        if not isinstance(selection, SelectionContext):
            raise ValueError("The editor selection must be a SelectionContext")
        selection.indices(base)
        self._document = document
        self._expected = base.ref
        self._selection = selection
        self._pending = None
        self._undo = []
        self._redo = []
        self._lock = RLock()

    @property
    def document(self) -> MoleculeDocument:
        return self._document

    @property
    def expected(self) -> GeometryRef:
        with self._lock:
            return self._expected

    @property
    def selection(self) -> SelectionContext:
        with self._lock:
            return self._selection

    @property
    def pending(self) -> Optional[EditPreview]:
        with self._lock:
            return self._pending

    @property
    def undo_entries(self) -> Tuple[EditHistoryEntry, ...]:
        with self._lock:
            return tuple(self._undo)

    @property
    def redo_entries(self) -> Tuple[EditHistoryEntry, ...]:
        with self._lock:
            return tuple(self._redo)

    @property
    def can_undo(self) -> bool:
        with self._lock:
            return bool(self._undo) and self._pending is None and self._document.head.ref == self._expected

    @property
    def can_redo(self) -> bool:
        with self._lock:
            return bool(self._redo) and self._pending is None and self._document.head.ref == self._expected

    def _check_head(self) -> GeometrySnapshot:
        base = self._document.head
        if base.ref != self._expected:
            raise StaleRevisionError("Another editor changed the document. Reset the edit history to continue")
        return base

    def set_selection(self, selection: SelectionContext) -> SelectionContext:
        with self._lock:
            base = self._check_head()
            if self._pending is not None:
                raise EditStateError("Confirm or cancel the current preview before changing the selection")
            if not isinstance(selection, SelectionContext):
                raise ValueError("The editor selection must be a SelectionContext")
            selection.indices(base)
            self._selection = selection
            return selection

    def preview(self, command: GeometryEditCommand) -> EditPreview:
        with self._lock:
            base = self._check_head()
            if not isinstance(command, GeometryEditCommand):
                raise ValueError("A GeometryEditCommand is required")
            if command.expected != self._expected:
                raise StaleRevisionError("The command's base revision differs from the current editor revision")
            molecule, ids = _apply(self._document, base, command)
            molecule.validate_structure(allow_empty=True)
            sketch_xy = _edit_sketch(self._document, base, command.operation, molecule, ids)
            if sketch_xy is not None:
                validate_sketch_xy(sketch_xy)
            if molecule == base.molecule and ids == base.atom_ids and sketch_xy == base.sketch_xy:
                raise _UnchangedEdit("The edit did not change the molecule or atom order")
            active = set(ids)
            preview = EditPreview(
                new_id(), command, base, molecule, AtomMapping(base.atom_ids, ids), self._selection,
                tuple(i for i in self._selection.atom_ids if i in active), _state_error(molecule), sketch_xy,
            )
            self._check_head()
            self._pending = preview
            return preview

    def _check_preview(self, preview: EditPreview):
        if self._pending is None or preview is not self._pending:
            raise EditStateError("The preview belongs to another editor, has expired or has been replaced")

    def commit(self, preview: EditPreview) -> EditResult:
        with self._lock:
            self._check_preview(preview)
            self._check_head()
            command = preview.command
            op = command.operation
            # The new snapshot already stores every atom and bond. Record the
            # sequence or accession that produced it without duplicating coordinates.
            request = ({"polymer": op.polymer, "source": op.source, "value": op.value}
                       if isinstance(op, GenerateBiopolymer) else asdict(op))
            if isinstance(op, InsertFragment):
                request.pop("polymer_roles")
                request.pop("backbone_links")
            parameters = (
                ("operation", command.operation.kind),
                ("base_snapshot_id", command.expected.snapshot_id),
                ("preview_id", preview.preview_id),
                ("request", json.dumps(request, ensure_ascii=False, allow_nan=False,
                                       sort_keys=True, separators=(",", ":"))),
            )
            links = None
            if isinstance(op, UseResultGeometry):
                parameters += (("result_geometry_snapshot_id", command.operation.source.snapshot_id),)
                roles, links = sketch_annotations(self._document, self._document.resolve(op.source))
            else:
                roles = op.polymer_roles if isinstance(op, (GenerateBiopolymer, InsertFragment)) else ""
                if isinstance(op, InsertFragment):
                    links = op.backbone_links
            if roles:
                parameters += (("polymer_roles", roles),)
            if links is not None:
                parameters += (("backbone_links", json.dumps(links, separators=(",", ":"))),)
            origin = Provenance("edit", "orcaview.editing", "1", parameters=parameters)
            after = self._document.publish_revision(
                command.expected, preview.molecule, preview.mapping.target_ids, origin,
                source_unit=preview.before.source_unit if isinstance(command.operation, (MoveSketchAtom, SetSketchLayout))
                else "angstrom", sketch_xy=preview.sketch_xy,
            )
            selected = preview.selection_after_ids
            if isinstance(command.operation, InsertFragment):
                selected = tuple(after.atom_ids[i] for i in preview.mapping.added_indices)
            selection = SelectionContext(after.ref, selected, preview.selection_before.mode)
            entry = EditHistoryEntry(command, preview.before, after, preview.selection_before, selection)
            self._undo.append(entry)
            self._redo.clear()
            self._expected, self._selection, self._pending = after.ref, selection, None
            return EditResult(after, AtomMapping(preview.before.atom_ids, after.atom_ids), selection,
                              "commit", preview.electronic_state_error)

    def cancel(self, preview: EditPreview) -> None:
        """Cancel even an externally stale preview, without touching the document."""
        with self._lock:
            self._check_preview(preview)
            self._pending = None

    def use_result_geometry(self, source: GeometryRef) -> Optional[EditResult]:
        """Adopt the displayed snapshot as one undoable edit, unless it is already active."""
        with self._lock:
            command = GeometryEditCommand(self._expected, UseResultGeometry(source))
            try:
                preview = self.preview(command)
            except _UnchangedEdit:
                return None
            return self.commit(preview)

    def _restore(self, undo: bool) -> EditResult:
        with self._lock:
            if self._pending is not None:
                raise EditStateError("Confirm or cancel the current preview first")
            before = self._check_head()
            source, destination = (self._undo, self._redo) if undo else (self._redo, self._undo)
            if not source:
                raise EditStateError("Nothing to undo" if undo else "Nothing to redo")
            entry = source[-1]
            target = entry.before if undo else entry.after
            saved = entry.selection_before if undo else entry.selection_after
            after = self._document.restore_revision(self._expected, target.ref)
            selection = SelectionContext(after.ref, saved.atom_ids, saved.mode)
            source.pop()
            destination.append(entry)
            self._expected, self._selection = after.ref, selection
            return EditResult(after, AtomMapping(before.atom_ids, after.atom_ids), selection,
                              "undo" if undo else "redo", _state_error(after.molecule))

    def undo(self) -> EditResult:
        return self._restore(True)

    def redo(self) -> EditResult:
        return self._restore(False)

    def reset_to_head(self) -> SelectionContext:
        """Explicitly accept an external change and discard local command history."""
        with self._lock:
            base = self._document.head
            active = set(base.atom_ids)
            selection = SelectionContext(base.ref, tuple(i for i in self._selection.atom_ids if i in active),
                                         self._selection.mode)
            self._undo.clear()
            self._redo.clear()
            self._pending = None
            self._expected, self._selection = base.ref, selection
            return selection
