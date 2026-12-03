"""Open a downloaded coordinate file and retain its archive source."""

from dataclasses import replace

from orcaview.application.structure_import import OpenedStructure
from orcaview.core.provenance import ArtifactRef
from orcaview.io.babel_structure import read_babel_structure


def open_archive_coordinates(path, archive_source):
    fmt = archive_source.format
    if fmt not in ("pdb", "mmcif"):
        raise ValueError("Choose a PDB or PDBx/mmCIF coordinate file.")
    raw = path.read_bytes()
    local = ArtifactRef.from_bytes(raw, fmt, str(path))
    if local.sha256 != archive_source.sha256:
        raise ValueError("The downloaded coordinate file changed before opening.")
    record = read_babel_structure(raw, path.stem, fmt, remove_periodicity=True)
    return OpenedStructure(replace(record, auxiliary_sources=(*record.auxiliary_sources, archive_source)), local)
