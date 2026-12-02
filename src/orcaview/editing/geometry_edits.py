"""Apply geometry commands to immutable snapshots and update their sketch coordinates."""

from dataclasses import replace
import math
from typing import Tuple

from orcaview.application.document import MoleculeDocument
from orcaview.core.models import Bond, DIRECTIONAL_STYLES
from orcaview.core.geometry import connected_component, display_bonds
from orcaview.core.symmetry import rotation_matrix
from orcaview.core.snapshots import GeometrySnapshot, SelectionContext

from .commands import (AddAtoms, AddHydrogen, AddHydrogens, AttachAtom, DeleteAtoms, GeometryEditCommand, InsertFragment, InsertRing, MoveAtom,
                       MoveSketchAtom, SetSketchLayout, OptimizeCoordinates, ReorderAtoms, ReplaceElement, SetBond, SetBondLength, SetDistance,
                       SetElectronicState, RotateFragment, TranslateFragment, GenerateBiopolymer, UseResultGeometry)
from .coordinates import bond_moving_atoms, edit_distance
from .hydrogens import attached_hydrogen
from .rings import insert_ring, open_direction


def _subset(base: GeometrySnapshot, order: Tuple[str, ...]):
    """Remap explicit bonds through stable IDs; never infer chemical bonds."""
    indices = SelectionContext(base.ref, order).indices(base)
    old_to_new = {old: new for new, old in enumerate(indices)}
    bonds = tuple(replace(b, a=old_to_new[b.a], b=old_to_new[b.b])
                  for b in base.molecule.bonds if b.a in old_to_new and b.b in old_to_new)
    return replace(base.molecule, atoms=tuple(base.molecule.atoms[i] for i in indices), bonds=bonds,
                   bonds_explicit=not order or base.molecule.bonds_explicit or bool(base.molecule.bonds and not bonds))


def _result_atom_ids(document, target, live_ids):
    active = set(live_ids)
    mapped = [atom_id if atom_id in active else None for atom_id in target.atom_ids]
    if None not in mapped:
        return tuple(mapped)
    # A prior adoption may have assigned a fresh ID to a deleted atom.
    # Reuse that ID only while it is live and its original source is recorded.
    for snapshot in reversed(document.records()[0]):
        origin = snapshot.provenance
        if (origin.producer != "orcaview.editing" or len(mapped) != len(snapshot.atom_ids)
                or dict(origin.parameters).get("result_geometry_snapshot_id") != target.ref.snapshot_id):
            continue
        for i, old in enumerate(snapshot.atom_ids):
            if mapped[i] is None and old in active:
                mapped[i] = old
        if None not in mapped:
            break
    return tuple(mapped)


def _place_fragment(existing, incoming):
    """Leave the first molecule in place; fit subsequent copies to its right."""
    if not existing:
        return incoming
    offsets = []
    for axis, (old, new) in enumerate(zip(zip(*existing), zip(*incoming))):
        if axis == 0:
            offsets.append(max(old) + 2.5 - min(new))
        else:
            offsets.append((min(old) + max(old) - min(new) - max(new)) / 2)
    return tuple(tuple(x + delta for x, delta in zip(point, offsets)) for point in incoming)


def _apply(document: MoleculeDocument, base: GeometrySnapshot, command: GeometryEditCommand):
    op, molecule, ids = command.operation, base.molecule, base.atom_ids
    if isinstance(op, GenerateBiopolymer):
        return op.molecule, (None,) * len(op.molecule.atoms)
    if isinstance(op, (SetSketchLayout, MoveSketchAtom)):
        return molecule, ids
    if isinstance(op, (OptimizeCoordinates, AddHydrogens)):
        bonds = display_bonds(molecule)
        if op.perceived_bonds is not None:
            old_edges = {tuple(sorted((b.a, b.b))) for b in bonds}
            new_edges = {tuple(sorted((b.a, b.b))) for b in op.perceived_bonds}
            if molecule.bonds_explicit or molecule.bonds or new_edges != old_edges:
                raise ValueError("The optimization returned an invalid bond graph.")
            bonds = op.perceived_bonds
        if isinstance(op, AddHydrogens):
            atoms = tuple(atom for _, atom in op.attachments)
            anchors = {atom_id: index for index, atom_id in enumerate(ids)}
            if any(parent not in anchors for parent, _ in op.attachments):
                raise ValueError("This snapshot does not contain the atom ID")
            added = tuple(Bond(anchors[parent], i) for i, (parent, _) in enumerate(op.attachments, len(ids)))
            return replace(molecule, atoms=molecule.atoms + atoms, bonds=bonds + added,
                           bonds_explicit=True), ids + (None,) * len(atoms)
        if len(op.coordinates) != len(ids):
            raise ValueError("The optimized coordinates do not match the atom count.")
        atoms = tuple(replace(atom, x=x, y=y, z=z) for atom, (x, y, z) in zip(molecule.atoms, op.coordinates))
        return replace(molecule, atoms=atoms, bonds=bonds, bonds_explicit=True), ids
    if isinstance(op, AddAtoms):
        return replace(molecule, atoms=molecule.atoms + op.atoms), ids + (None,) * len(op.atoms)
    if isinstance(op, InsertFragment):
        xyz = _place_fragment(base.coordinates(), tuple((a.x, a.y, a.z) for a in op.atoms))
        new_atoms = tuple(replace(atom, x=x, y=y, z=z) for atom, (x, y, z) in zip(op.atoms, xyz))
        new_bonds = tuple(replace(bond, a=bond.a + len(ids), b=bond.b + len(ids)) for bond in op.bonds)
        return replace(molecule, atoms=molecule.atoms + new_atoms, bonds=display_bonds(molecule) + new_bonds,
                       bonds_explicit=True), ids + (None,) * len(new_atoms)
    if isinstance(op, (AttachAtom, AddHydrogen)):
        anchor = base.index_of(op.anchor_id)
        bonds = display_bonds(molecule)
        if isinstance(op, AddHydrogen):
            atom = attached_hydrogen(molecule, anchor, bonds)
            bond = Bond(anchor, len(ids))
        else:
            atom = op.atom
            bond = Bond(anchor, len(ids), op.order, op.style)
        return replace(molecule, atoms=molecule.atoms + (atom,), bonds=bonds + (bond,),
                       bonds_explicit=True), ids + (None,)
    if isinstance(op, InsertRing):
        anchor = None if op.anchor_id is None else base.index_of(op.anchor_id)
        updated = insert_ring(molecule, op, anchor)
        return updated, ids + (None,) * (len(updated.atoms) - len(ids))
    if isinstance(op, DeleteAtoms):
        # Validate every requested ID before deriving the surviving state.
        SelectionContext(base.ref, op.atom_ids).indices(base)
        removed = set(op.atom_ids)
        order = tuple(i for i in ids if i not in removed)
        return _subset(base, order), order
    if isinstance(op, ReorderAtoms):
        if set(op.atom_ids) != set(ids):
            raise ValueError("Reordering must contain every current atom ID exactly once")
        return _subset(base, op.atom_ids), op.atom_ids
    if isinstance(op, (ReplaceElement, MoveAtom)):
        row = base.index_of(op.atom_id)
        atoms = list(molecule.atoms)
        if isinstance(op, ReplaceElement):
            atoms[row] = replace(atoms[row], element=op.element)
        else:
            atoms[row] = replace(atoms[row], x=op.x, y=op.y, z=op.z)
        return replace(molecule, atoms=tuple(atoms)), ids
    if isinstance(op, (TranslateFragment, RotateFragment)):
        bonds = display_bonds(molecule)
        moving = connected_component(bonds, base.index_of(op.atom_id))
        if isinstance(op, RotateFragment):
            points = _rotated_fragment(base.coordinates(), moving, op)
            atoms = tuple(replace(atom, x=x, y=y, z=z) if i in moving else atom
                          for i, (atom, (x, y, z)) in enumerate(zip(molecule.atoms, points)))
        else:
            atoms = tuple(replace(atom, x=atom.x + op.dx, y=atom.y + op.dy, z=atom.z + op.dz)
                          if i in moving else atom for i, atom in enumerate(molecule.atoms))
        if atoms == molecule.atoms:
            return molecule, ids
        # Keep the original topology even when two XYZ fragments pass close together.
        return replace(molecule, atoms=atoms, bonds=bonds, bonds_explicit=True), ids
    if isinstance(op, SetBond):
        a, b = base.index_of(op.atom_a), base.index_of(op.atom_b)
        edge = {a, b}
        bonds = list(display_bonds(molecule))
        for i, bond in enumerate(bonds):
            if {bond.a, bond.b} == edge:
                if op.order:
                    if op.style not in DIRECTIONAL_STYLES:
                        a, b = bond.a, bond.b
                    bonds[i] = Bond(a, b, op.order, op.style)
                else:
                    bonds.pop(i)
                break
        else:
            if not op.order:
                raise ValueError("There is no bond between these atoms.")
            if op.style not in DIRECTIONAL_STYLES:
                a, b = sorted(edge)
            bonds.append(Bond(a, b, op.order, op.style))
        return replace(molecule, bonds=tuple(bonds), bonds_explicit=True), ids
    if isinstance(op, SetElectronicState):
        return replace(molecule, charge=op.charge, multiplicity=op.multiplicity), ids
    if isinstance(op, UseResultGeometry):
        target = document.resolve(op.source)
        chosen = document.molecule_with_topology(target)
        return chosen, _result_atom_ids(document, target, ids)
    if isinstance(op, SetDistance):
        edited = edit_distance(base, op.coordinate, op.target, op.moving_atom_ids, op.fixed_atom_ids)
        if isinstance(op, SetBondLength):
            bonds = display_bonds(molecule)
            if set(op.moving_atom_ids) != set(bond_moving_atoms(base, op.coordinate, bonds)):
                raise ValueError("Changing the bond length requires moving the entire group on that side.")
            edited = replace(edited, bonds=bonds, bonds_explicit=True)
        return edited, ids
    raise ValueError("Unsupported edit operation")


def _rotated_fragment(points, moving, op):
    if len(moving) == 1 or op.degrees % 360 == 0:
        return points
    matrix = rotation_matrix(op.axis, math.radians(op.degrees))
    center = tuple(sum(column) / len(moving) for column in zip(*(points[i] for i in moving)))
    result = list(points)
    for i in moving:
        relative = tuple(value - origin for value, origin in zip(points[i], center))
        result[i] = tuple(origin + sum(a * b for a, b in zip(row, relative))
                          for origin, row in zip(center, matrix))
    return tuple(result)


def _edit_sketch(document, base, op, molecule, ids):
    if isinstance(op, GenerateBiopolymer):
        return None
    if isinstance(op, InsertFragment):
        if base.sketch_xy is None and op.sketch_xy is None:
            return None
        existing = base.sketch_xy or tuple((a.x, a.y) for a in base.molecule.atoms)
        incoming = op.sketch_xy or tuple((a.x, a.y) for a in op.atoms)
        return existing + _place_fragment(existing, incoming)
    if isinstance(op, (TranslateFragment, RotateFragment)):
        if base.sketch_xy is None or not op.move_sketch:
            return base.sketch_xy
        moving = connected_component(display_bonds(molecule), base.index_of(op.atom_id))
        if isinstance(op, RotateFragment):
            return _rotated_fragment(base.sketch_xy, moving, op)
        return tuple((x + op.dx, y + op.dy) if i in moving else (x, y)
                     for i, (x, y) in enumerate(base.sketch_xy))
    if isinstance(op, SetSketchLayout):
        if len(op.xy) != len(ids):
            raise ValueError("The number of sketch positions does not match the number of atoms.")
        return op.xy
    if isinstance(op, (OptimizeCoordinates, MoveSketchAtom)):
        # The first 3D optimization freezes the drawing that the user sees.
        xy = base.sketch_xy or tuple((atom.x, atom.y) for atom in base.molecule.atoms)
        if isinstance(op, MoveSketchAtom):
            i = base.index_of(op.atom_id)
            return xy[:i] + ((op.x, op.y),) + xy[i + 1:]
        return xy
    if isinstance(op, UseResultGeometry):
        target = document.resolve(op.source)
        if target.sketch_xy is not None:
            return target.sketch_xy
    points = base.remap_sketch(molecule, ids)
    if points is None:
        return None
    if isinstance(op, InsertRing):
        # Find an open sector of the drawing independently of the conformer.
        anchor = None if op.anchor_id is None else base.index_of(op.anchor_id)
        drawing = base.sketch_molecule()
        drawing = replace(drawing, atoms=tuple(replace(atom, z=0.) for atom in drawing.atoms),
                          bonds_explicit=base.molecule.bonds_explicit)
        center = (*op.center[:2], 0.) if op.center is not None else None
        layout_ring = insert_ring(drawing, replace(op, plane="XY", center=center), anchor)
        return tuple((atom.x, atom.y) for atom in layout_ring.atoms)
    if isinstance(op, AttachAtom):
        anchor = base.index_of(op.anchor_id)
        origin = base.molecule.atoms[anchor]
        x, y = points[anchor]
        return points[:-1] + ((x + (op.atom.x - origin.x), y + (op.atom.y - origin.y)),)
    if isinstance(op, (AddHydrogen, AddHydrogens)):
        anchors = ((op.anchor_id,) if isinstance(op, AddHydrogen) else tuple(a for a, _ in op.attachments))
        placed = list(base.sketch_xy)
        for atom_id in anchors:
            index = len(placed)
            anchor = base.index_of(atom_id)
            bonds = (bond for bond in molecule.bonds if bond.a < index and bond.b < index)
            angle = open_direction(anchor, bonds, placed, 0, 1)
            parent, atom = molecule.atoms[anchor], molecule.atoms[index]
            length = math.dist((parent.x, parent.y, parent.z), (atom.x, atom.y, atom.z))
            x, y = placed[anchor]
            placed.append((x + length * math.cos(angle), y + length * math.sin(angle)))
        return tuple(placed)
    return points
