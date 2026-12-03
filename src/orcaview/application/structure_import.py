"""Open structure files into independent molecular documents; no Qt dependencies."""

from dataclasses import dataclass, field, replace
from concurrent.futures import CancelledError
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
from tempfile import TemporaryDirectory
from typing import Optional

from orcaview import __version__
from orcaview.application.document import MoleculeDocument
from orcaview.application.session import Session
from orcaview.core.provenance import ArtifactRef, Provenance
from orcaview.io.babel_structure import (
    BABEL_FORMATS, XYZFrame, has_mmcif_header, has_xyz_header, read_babel_structure, read_xyz_frames,
)
from orcaview.io.cube import CubeData, read_cube
from orcaview.io.molden_orbitals import MoldenOrbitals, read_molden_orbitals
from orcaview.io.nwchem_input import read_nwchem_input
from orcaview.io.qchem_input import read_qchem_input
from orcaview.io.quantum_structure import QUANTUM_FORMATS, read_quantum_structure
from orcaview.io.rdkit_json import RDKIT_EXTENSIONS, RDKitDocument, has_rdkit_json_header, parse_rdkit_json
from orcaview.io.structure_record import PeriodicStructureError, StructureRecord
from orcaview.orca.gbw import file_state, publish_molden, run_converter
from orcaview.orca.gbw_molden import has_builtin_layout
from orcaview.orca.orbital_files import ORCA_ORBITAL_SUFFIXES, molden_destination, orbital_kind
from orcaview.preferences import read_preferences


_EXTRA_FORMATS = {".qcin": "qchem-input", ".in": "qchem-input", ".input": "quantum-input", ".nw": "nwchem-input",
                  ".nwi": "nwchem-input", **dict.fromkeys(ORCA_ORBITAL_SUFFIXES, "orca-gbw"),
                  ".cube": "gaussian-cube", ".cub": "gaussian-cube", ".trj": "xyz", ".allxyz": "xyz"}
_MOLECULE_FORMATS = {**BABEL_FORMATS, **dict.fromkeys(RDKIT_EXTENSIONS, "rdkit-json")}
_FORMATS = {**_MOLECULE_FORMATS, **QUANTUM_FORMATS, **_EXTRA_FORMATS}
_SUFFIXES = tuple(suffix for suffix in sorted(_FORMATS, key=len, reverse=True) if suffix.startswith("."))
_WAVEFUNCTION = {"molden", "gaussian-fchk", "wfn", "wfx", "mwfn", "orca-gbw"}
_FILE_PROBE_BYTES = 64 * 1024


def _probe_structure(raw):
    if raw is None:
        return None
    probe = raw[:_FILE_PROBE_BYTES]
    if has_xyz_header(probe):
        return "xyz"
    if has_rdkit_json_header(probe):
        return "rdkit-json"
    if has_mmcif_header(probe):
        return "mmcif"
    return None


def structure_format(path, raw=None):
    name = path.name.lower()
    content_format = _probe_structure(raw)
    if content_format is not None:
        return content_format
    if name in _FORMATS:
        return _FORMATS[name]
    for suffix in _SUFFIXES:
        if name.endswith(suffix):
            fmt = _FORMATS[suffix]
            if raw is not None and suffix in (".in", ".inp", ".input"):
                # These extensions are shared by several electronic structure packages.
                content = raw.removeprefix(b"\xef\xbb\xbf")
                for header, candidate in (
                    (rb"^[ \t]*\$molecule[ \t]*\r?$", "qchem-input"),
                    (rb"^[ \t]*(?:\*[ \t]*(?:xyz(?:file)?|int(?:ernal)?)\b|%coords\b)", "orca-input"),
                    (rb"^[ \t]*geometry\b[\s\S]*?(?:^|;)[ \t]*end\b", "nwchem-input"),
                    (rb"^[ \t]*#(?:[pnt]\b|[ \t]+\w)", "gaussian-input"),
                ):
                    if re.search(header, content, re.I | re.M):
                        return candidate
                if fmt == "quantum-input":
                    raise ValueError("Could not identify the quantum chemistry program or an explicit geometry section.")
            return fmt
    raise ValueError(f"Unsupported file type: {path.name}")


def open_file_format(path, raw=None):
    """Recognize content signatures before using the filename for other readers."""
    if raw is None and path.is_file():
        with path.open("rb") as stream:
            raw = stream.read(_FILE_PROBE_BYTES)
    content_format = _probe_structure(raw)
    if content_format is not None:
        return content_format
    suffix = path.suffix.lower()
    if suffix == ".json":
        return "orcaview-project"
    if suffix in (".out", ".log"):
        return "orca-output"
    try:
        return structure_format(path)
    except ValueError:
        # A symbolic link can have a name without the target's suffix.
        if path.is_symlink() and path.is_file():
            return open_file_format(path.resolve(), raw)
        raise


def open_file_filters(translate=str):
    def patterns(keys):
        return " ".join("*" + key if key.startswith(".") else f"{key.upper()} {key}" for key in keys)

    structure = patterns(_MOLECULE_FORMATS)
    inputs = patterns(key for key, value in _FORMATS.items()
                      if key not in _MOLECULE_FORMATS and value not in _WAVEFUNCTION
                      and value not in {"gaussian-cube", "xyz"})
    waves = patterns(key for key, value in _FORMATS.items() if value in _WAVEFUNCTION)
    cubes = patterns(key for key, value in _FORMATS.items() if value == "gaussian-cube")
    groups = (("Supported files", f"{structure} *.trj *.allxyz {inputs} {waves} {cubes} *.out *.log *.oview.json *.json"),
              ("Molecular and crystal structures", structure), ("XYZ trajectories", "*.xyz *.extxyz *.trj *.allxyz"),
              ("RDKit molecule JSON", f"{patterns(RDKIT_EXTENSIONS)} *.json"),
              ("Quantum chemistry input", inputs),
              ("ORCA output and logs", "*.out *.log"), ("Wavefunctions", waves), ("Cube grids", cubes),
              ("OrcaView projects", "*.oview.json *.json"), ("All files", "*"))
    return ";;".join(f"{translate(label)} ({pattern})" for label, pattern in groups)


@dataclass(frozen=True)
class PeriodicFile:
    raw: bytes
    auxiliary: Optional[ArtifactRef] = None


@dataclass(frozen=True)
class OpenedTrajectory:
    frames: tuple[XYZFrame, ...]
    source: ArtifactRef = field(compare=False)


@dataclass(frozen=True)
class OpenedStructure:
    record: StructureRecord
    source: ArtifactRef
    orbitals: Optional[MoldenOrbitals] = None
    orbital_error: str = ""
    cube_grid: Optional[CubeData] = None

    def session(self, calculation):
        record = self.record
        parameters = [("unit_source", record.unit_source)]
        if self.orbitals:
            parameters.append(("molecular_orbitals", str(len(self.orbitals.orbitals))))
        if self.cube_grid:
            parameters.append(("cube_fields", str(len(self.cube_grid.fields))))
            parameters.append(("input_electronic_state", "neutral parity default"))
        if record.polymer_roles:
            parameters.append(("polymer_roles", record.polymer_roles))
        if record.backbone_links is not None:
            parameters.append(("backbone_links", json.dumps(record.backbone_links, separators=(",", ":"))))
        if record.generated_3d:
            parameters.append(("geometry_generation", "Open Babel 3D"))
        if record.optimization_method:
            parameters.append(("geometry_optimization", f"Open Babel {record.optimization_method}"))
        if record.removed_periodicity:
            parameters.append(("periodicity", "removed"))
        origin = Provenance("import", "orcaview.structure-import", __version__,
                            (self.source, *record.auxiliary_sources), tuple(parameters))
        document = MoleculeDocument.from_molecule(record.molecule, origin, source_unit=record.source_unit)
        session = Session.from_document(document, calculation, self.source.path_hint)
        session.molden_orbitals = self.orbitals
        session.cube_grid = self.cube_grid
        return session


@dataclass(frozen=True)
class PreparedRDKit:
    document: RDKitDocument
    source: ArtifactRef

    @property
    def record_names(self):
        return self.document.record_names

    def select(self, number=1, *, optimize_3d=False, cancel=None):
        from orcaview.application.rdkit_geometry import prepare_geometry

        if cancel is not None and cancel.is_set():
            raise CancelledError()
        record = prepare_geometry(self.document.geometry(number), optimize_3d)
        if cancel is not None and cancel.is_set():
            raise CancelledError()
        return OpenedStructure(record, self.source)


def _prepared_rdkit(path, raw):
    return PreparedRDKit(parse_rdkit_json(raw, path.stem), ArtifactRef.from_bytes(raw, "rdkit-json", str(path)))


def prepare_rdkit_open(path):
    """Read a collection once, then select and prepare a single molecule for display."""
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError("Select a regular file.")
    return _prepared_rdkit(path, path.read_bytes())


def find_converter(*, desktop=True):
    name = "orca_2mkl.exe" if os.name == "nt" else "orca_2mkl"
    saved = read_preferences("orca-tools", {"converter": ""})["converter"]
    candidates = [os.environ.get("ORCAVIEW_ORCA_2MKL"), saved]
    for variable in ("ORCADIR", "ORCA_PATH"):
        if os.environ.get(variable):
            directory = Path(os.environ[variable]).expanduser()
            candidates.append((directory.parent if directory.is_file() else directory) / name)
    candidates.append(shutil.which(name))
    orca = shutil.which("orca")
    if orca:
        candidates.append(Path(orca).resolve().with_name(name))
    if desktop:
        candidates.extend([Path.home() / "software/orca" / name, Path("/opt/orca") / name])
        if os.name == "nt":
            candidates.append(Path(os.environ.get("SystemDrive", "C:") + "/orca") / name)
        # A desktop launched outside a shell may not inherit the user's PATH.
        local = list((Path.home() / "software").glob("orca-*/" + name))
        if len(local) == 1:
            candidates.extend(local)
    for item in candidates:
        if item and Path(item).is_file() and os.access(item, os.X_OK):
            return Path(item).resolve()
    return None


def _convert_orbital_file(path, raw, work, converter, cancel):
    kind = orbital_kind(path)
    if kind == "mo":
        return run_converter(raw, work, converter, cancel)
    return run_converter(raw, work, converter, cancel, kind=kind)


def _opened_gbw(path, raw, *, remove_periodicity=False, cancel=None):
    with TemporaryDirectory(prefix="orcaview-gbw-") as directory:
        converter = None if has_builtin_layout(raw) else find_converter(desktop=False)
        output = _convert_orbital_file(path, raw, Path(directory), converter, cancel)
        molden = output.read_bytes()
        record = read_quantum_structure(output, molden, remove_periodicity=remove_periodicity)
    record = replace(record, molecule=replace(record.molecule, name=path.stem))
    return _opened_molden(path, molden, record, source=ArtifactRef.from_bytes(raw, "orca-gbw", str(path)))


def _opened_molden(path, raw, record, *, source=None):
    source = source or ArtifactRef.from_bytes(raw, "molden", str(path))
    try:
        orbitals = read_molden_orbitals(raw, record.molecule, kind=orbital_kind(path)) if not record.removed_periodicity else None
    except (ValueError, ArithmeticError) as exc:
        # A geometry-only import still works when the orbital dialect is unsupported.
        return OpenedStructure(record, source, orbital_error=str(exc))
    if orbitals:
        record = replace(record, molecule=orbitals.molecule)
    return OpenedStructure(record, source, orbitals)


@dataclass
class PreparedMolden:
    opened: OpenedStructure
    folder: TemporaryDirectory
    staged: Path
    destination: Path
    expected: Optional[tuple]
    gbw: Path
    gbw_state: tuple

    def publish(self):
        try:
            if file_state(self.gbw, follow_links=True) != self.gbw_state:
                raise ValueError("The GBW changed during conversion. Reopen it to convert the current file.")
            publish_molden(self.staged, self.destination, self.expected)
        finally:
            self.folder.cleanup()
        return self.opened


def prepare_gbw_open(path, converter, expected, cancel=None, *, destination=None):
    """Stage and validate a Molden file before the caller publishes it."""
    path = Path(path).absolute()
    target = molden_destination(path) if destination is None else Path(destination).absolute()
    initial = file_state(path, follow_links=True)
    raw = path.read_bytes()
    gbw = ArtifactRef.from_bytes(raw, "orca-gbw", str(path))
    folder = TemporaryDirectory(prefix=".orcaview-gbw-", dir=target.parent)
    try:
        output = _convert_orbital_file(path, raw, Path(folder.name), converter, cancel)
        if cancel is not None and cancel.is_set():
            raise CancelledError()
        molden = output.read_bytes()
        record = read_quantum_structure(target, molden)
        opened = _opened_molden(target, molden, replace(record, auxiliary_sources=(gbw,)))
        if opened.orbitals is None:
            raise ValueError(opened.orbital_error or "The converter output contains no molecular orbitals.")
        return PreparedMolden(opened, folder, output, target, expected, path, initial)
    except BaseException:
        folder.cleanup()
        raise


def orbital_source(session):
    """Find the verified orbital artifact recorded by a structure import."""
    origin = session.document.records()[0][0].provenance
    parameters = dict(origin.parameters)
    formats = {"molecular_orbitals": "molden", "cube_fields": "gaussian-cube"}
    supported = {fmt for key, fmt in formats.items() if key in parameters}
    if "molden" in supported:
        supported.add("orca-gbw")
    return next((a for a in origin.parents if a.format in supported and a.sha256 and a.path_hint), None)


def linked_orbital_paths(source, project_path=None):
    original = Path(source.path_hint)
    candidates = [original]
    name = PureWindowsPath(source.path_hint).name if "\\" in source.path_hint else original.name
    if project_path:
        candidates.append(Path(project_path).parent / name)
    return tuple(dict.fromkeys(candidates))


def read_linked_orbitals(source, project_path=None, cancel=None):
    paths = linked_orbital_paths(source, project_path)
    name = PureWindowsPath(source.path_hint).name
    existing = [path for path in paths if path.is_file()]
    if not existing:
        raise ValueError(f"Linked orbital file not found: {name}")
    for path in existing:
        if cancel is not None and cancel.is_set():
            raise CancelledError()
        raw = path.read_bytes()
        if ArtifactRef.from_bytes(raw, source.format).sha256 == source.sha256:
            break
    else:
        if source.format == "gaussian-cube":
            raise ValueError("The Cube file has changed since this project was saved. Open the file separately.")
        if source.format == "orca-gbw":
            raise ValueError("The GBW file has changed since this project was saved. Open the file separately.")
        raise ValueError("The Molden file has changed since this project was saved. Open the file separately.")
    if source.format == "gaussian-cube":
        return read_cube(path, raw, cancel)
    if source.format == "orca-gbw":
        opened = _opened_gbw(path, raw, cancel=cancel)
        if opened.orbitals is None:
            raise ValueError(opened.orbital_error or "The converter output contains no molecular orbitals.")
        return opened.orbitals
    molecule = read_quantum_structure(path, raw, format_id="molden").molecule
    wave = read_molden_orbitals(raw, molecule, kind=orbital_kind(source.path_hint))
    if wave is None:
        raise ValueError("This Molden file contains no molecular orbitals.")
    return wave


def read_structure_file(path, confirmation=None, cancel=None, *, optimize_3d=False, rdkit_record=1):
    path = Path(path).resolve()
    if not path.is_file() and confirmation is None:
        raise ValueError("Select a regular file.")
    raw = path.read_bytes() if confirmation is None else confirmation.raw
    fmt = structure_format(path, raw)
    if fmt == "rdkit-json":
        return _prepared_rdkit(path, raw).select(rdkit_record, optimize_3d=optimize_3d, cancel=cancel)
    if optimize_3d or rdkit_record != 1:
        raise ValueError("RDKit molecule selection and import optimization require an RDKit molecule JSON file.")
    if fmt == "gaussian-cube":
        cube = read_cube(path, raw, cancel)
        record = StructureRecord(cube.molecule, source_unit=cube.source_unit)
        return OpenedStructure(record, ArtifactRef.from_bytes(raw, fmt, str(path)), cube_grid=cube)
    strip_cell = confirmation is not None
    try:
        if fmt == "xyz":
            frames = read_xyz_frames(raw, path.stem, remove_periodicity=strip_cell, cancel=cancel)
            if len(frames) > 1:
                return OpenedTrajectory(frames, ArtifactRef.from_bytes(raw, "xyz-trajectory", str(path)))
            record = frames[0].record
        elif fmt in BABEL_FORMATS.values():
            record = read_babel_structure(raw, path.stem, fmt, remove_periodicity=strip_cell)
        elif fmt == "qchem-input":
            record = read_qchem_input(path, raw, remove_periodicity=strip_cell)
        elif fmt == "nwchem-input":
            record = read_nwchem_input(path, raw, remove_periodicity=strip_cell)
        elif fmt == "orca-gbw":
            return _opened_gbw(path, raw, remove_periodicity=strip_cell, cancel=cancel)
        else:
            record = read_quantum_structure(path, raw, remove_periodicity=strip_cell, format_id=fmt)
    except PeriodicStructureError as exc:
        if strip_cell:
            raise ValueError("Could not extract a nonperiodic structure from the file.") from exc
        return PeriodicFile(raw, getattr(exc, "source", None))
    if strip_cell and confirmation.auxiliary is not None:
        source = confirmation.auxiliary
        if not any(item.sha256 == source.sha256 and item.path_hint == source.path_hint
                   for item in record.auxiliary_sources):
            raise ValueError("The referenced coordinate file changed during confirmation. Reopen the input file.")
    if fmt == "molden":
        return _opened_molden(path, raw, record)
    return OpenedStructure(record, ArtifactRef.from_bytes(raw, fmt, str(path)))
