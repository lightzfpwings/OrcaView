"""Choose display geometry or opt in to Open Babel preoptimization on import."""

from dataclasses import replace

from orcaview.core.models import Atom
from orcaview.io.structure_record import StructureRecord


def prepare_geometry(geometry, optimize_3d):
    molecule = geometry.molecule
    if optimize_3d:
        from orcaview.editing.optimization import optimize_structure

        if geometry.dimension < 3 and geometry.has_stereo:
            raise ValueError("Generate a 3D conformer in RDKit before optimizing this stereochemical molecule.")
        optimized = optimize_structure(molecule, "3D")
        return StructureRecord(optimized.molecule, generated_3d=geometry.dimension < 3,
                               optimization_method=optimized.method)
    if geometry.dimension == 0 and molecule.bonds:
        from orcaview.editing.optimization import clean_sketch

        points = clean_sketch(molecule)
        molecule = replace(molecule, atoms=tuple(Atom(atom.element, x, y, 0.)
                                                for atom, (x, y) in zip(molecule.atoms, points)))
    return StructureRecord(molecule)
