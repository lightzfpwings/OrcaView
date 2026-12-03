"""Serialize a bonded component with local indices for use in the clipboard or files."""

from dataclasses import asdict, replace
import json

from orcaview.core.geometry import connected_component, display_bonds
from orcaview.core.models import Atom, Bond
from orcaview.editing.commands import InsertFragment


def selected_fragment(snapshot, selected, polymer_roles="", backbone_links=None):
    if not selected or any(i < 0 or i >= len(snapshot.atom_ids) for i in selected):
        raise ValueError("Select atoms from one molecule to copy.")
    bonds = display_bonds(snapshot.molecule)
    component = connected_component(bonds, selected[0])
    if not component.issuperset(selected):
        raise ValueError("Select atoms from one molecule to copy.")
    indices = sorted(component)
    local = {old: new for new, old in enumerate(indices)}
    return InsertFragment(
        tuple(snapshot.molecule.atoms[i] for i in indices),
        tuple(replace(bond, a=local[bond.a], b=local[bond.b]) for bond in bonds
              if bond.a in local and bond.b in local),
        tuple(snapshot.sketch_xy[i] for i in indices) if snapshot.sketch_xy is not None else None,
        "".join(polymer_roles[i] for i in indices) if polymer_roles else "",
        (tuple((local[a], local[b]) for a, b in backbone_links if a in local and b in local)
         if backbone_links is not None else None),
    )


def encode_fragment(fragment):
    return json.dumps({"version": 1, **asdict(fragment)}, allow_nan=False).encode("utf-8")


def decode_fragment(payload):
    try:
        data = json.loads(payload)
        if type(data) is not dict or type(data["version"]) is not int or data["version"] != 1:
            raise ValueError("Unsupported clipboard version")
        sketch_xy = data["sketch_xy"]
        if not isinstance(data["atoms"], list) or not isinstance(data["bonds"], list):
            raise ValueError("Invalid clipboard atoms or bonds")
        if sketch_xy is not None and not isinstance(sketch_xy, list):
            raise ValueError("Invalid clipboard sketch")
        return InsertFragment(
            tuple(Atom(**atom) for atom in data["atoms"]),
            tuple(Bond(**bond) for bond in data["bonds"]),
            tuple(tuple(point) for point in sketch_xy) if sketch_xy is not None else None,
            data.get("polymer_roles", ""),
            tuple(tuple(edge) for edge in data["backbone_links"]) if data.get("backbone_links") is not None else None,
        )
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise ValueError("The molecule fragment could not be read.") from exc
