"""Atomically write a calculated scalar field using Gaussian Cube axis order."""

from concurrent.futures import CancelledError
from pathlib import Path
from tempfile import NamedTemporaryFile

from orcaview.core.elements import ATOMIC_NUMBERS
from orcaview.core.units import BOHR_IN_ANGSTROM


def write_field_cube(path, cube, core_electrons=(), cancel=None):
    grid = cube.grid
    destination = Path(path)
    if core_electrons is None:
        raise ValueError("The effective nuclear charges are unknown. A Cube atom header cannot be written.")
    if len(cube.fields) != 1:
        raise ValueError("Field export requires a single scalar field.")
    stream = NamedTemporaryFile(mode="w", encoding="ascii", newline="\n", dir=destination.parent,
                                prefix=".orcaview-", delete=False)
    def coordinates(values):
        return " ".join(f"{v / BOHR_IN_ANGSTROM: .10f}" for v in values)
    try:
        with stream:
            stream.write("\n".join(cube.comments) + "\n")
            stream.write(f"{len(cube.molecule.atoms):5d} {coordinates(grid.origin)}\n")
            for count, step in zip(grid.shape, grid.steps):
                stream.write(f"{count:5d} {coordinates(step)}\n")
            for i, atom in enumerate(cube.molecule.atoms):
                z = ATOMIC_NUMBERS[atom.element]
                charge = z - (core_electrons[i] if core_electrons else 0)
                stream.write(f"{z:5d} {charge: .6f} {coordinates((atom.x, atom.y, atom.z))}\n")
            values = cube.fields[0].values
            nz = grid.shape[2]
            for row in range(0, len(values), nz):
                if cancel is not None and cancel.is_set():
                    raise CancelledError()
                for first in range(row, row + nz, 6):
                    stream.write(" ".join(f"{v: .8e}" for v in values[first:min(first+6, row+nz)]) + "\n")
        if cancel is not None and cancel.is_set():
            raise CancelledError()
        Path(stream.name).replace(destination)
    finally:
        Path(stream.name).unlink(missing_ok=True)
