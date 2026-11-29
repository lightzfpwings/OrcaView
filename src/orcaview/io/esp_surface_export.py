"""Write a colored density surface with physical per-vertex ESP samples."""

from concurrent.futures import CancelledError
from pathlib import Path
from tempfile import NamedTemporaryFile

from orcaview.results.field_catalog import potential_rgb


def write_esp_ply(path, surface, level, cancel=None):
    if not surface.faces or len(surface.vertices) != len(surface.potential):
        raise ValueError("There is no ESP-mapped density surface at this isovalue.")
    destination = Path(path)
    temp = NamedTemporaryFile(mode="w", dir=destination.parent, prefix=".orcaview-", delete=False,
                              encoding="ascii", newline="\n")
    try:
        with temp:
            temp.write(f"ply\nformat ascii 1.0\ncomment positions in angstrom\n"
                       f"comment electron_density_isovalue_e_per_bohr3 {level:.12g}\n"
                       f"comment symmetric_esp_color_limit_Eh_per_e {surface.color_limit:.12g}\n"
                       f"element vertex {len(surface.vertices)}\n"
                       "property double x\nproperty double y\nproperty double z\n"
                       "property double esp_Eh_per_e\nproperty uchar red\nproperty uchar green\nproperty uchar blue\n"
                       f"element face {len(surface.faces)}\nproperty list uchar int vertex_indices\nend_header\n")
            for i, ((x, y, z), v) in enumerate(zip(surface.vertices, surface.potential)):
                if i % 512 == 0 and cancel is not None and cancel.is_set():
                    raise CancelledError()
                r, g, b = potential_rgb(v, surface.color_limit)
                temp.write(f"{x:.12g} {y:.12g} {z:.12g} {v:.12g} {r} {g} {b}\n")
            for i, face in enumerate(surface.faces):
                if i % 512 == 0 and cancel is not None and cancel.is_set():
                    raise CancelledError()
                temp.write(f"{len(face)-1} " + " ".join(map(str, face[:-1])) + "\n")
        if cancel is not None and cancel.is_set():
            raise CancelledError()
        Path(temp.name).replace(destination)
    finally:
        Path(temp.name).unlink(missing_ok=True)
