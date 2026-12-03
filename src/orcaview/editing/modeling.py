"""Prepare a modeling command for one immutable editing revision."""

from .commands import AddHydrogens, GenerateBiopolymer, OptimizeCoordinates, SetSketchLayout
from .hydrogens import missing_hydrogens
from .hydrogen_bonds import optimize_hydrogen_bonds
from .optimization import clean_sketch, optimize_structure


def modeling_operation(snapshot, mode, **options):
    molecule = snapshot.molecule
    if mode == "HB":
        return optimize_hydrogen_bonds(snapshot, **options)
    if mode == "H":
        added, perceived = missing_hydrogens(molecule)
        return AddHydrogens(tuple((snapshot.atom_ids[i], atom) for i, atom in added), perceived)
    if mode == "2D":
        return SetSketchLayout(clean_sketch(molecule, snapshot.sketch_xy))
    if mode == "3D":
        result = optimize_structure(molecule, mode)
        xyz = tuple((atom.x, atom.y, atom.z) for atom in result.molecule.atoms)
        implicit = not (molecule.bonds or molecule.bonds_explicit)
        return OptimizeCoordinates(result.method, xyz, result.molecule.bonds if implicit else None)
    raise ValueError("Unknown modeling operation")


def biopolymer_operation(polymer, value):
    """Build the same editable geometry for a PDB accession or a one-letter sequence."""
    if polymer not in ("protein", "dna") or not isinstance(value, str):
        raise ValueError("Choose protein or DNA and enter a PDB ID or sequence.")
    value = value.strip()
    if value[:1].isdigit() or value.lower().startswith("pdb_"):
        from orcaview.io.biopolymer_record import load_pdb_record
        record = load_pdb_record(polymer, value)
        source, value = "pdb", value.upper()
    else:
        from orcaview.io.biopolymer_sequence import build_sequence_record
        record = build_sequence_record(polymer, value)
        source = "sequence"
    return GenerateBiopolymer(record.molecule, polymer, source, value, record.polymer_roles)
