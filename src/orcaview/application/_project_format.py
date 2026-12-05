"""Strict decoders for the JSON wire format. No paths are followed while decoding."""

from dataclasses import asdict, fields

from orcaview import (ADVANCED_PROJECT_SCHEMA_VERSION, BLOCK_PROJECT_SCHEMA_VERSION, BOND_STYLE_PROJECT_SCHEMA_VERSION,
                      EMPTY_DRAFT_PROJECT_SCHEMA_VERSION, HYDROGEN_BOND_PROJECT_SCHEMA_VERSION,
                      INPUT_TEXT_PROJECT_SCHEMA_VERSION, NORMAL_MODES_PROJECT_SCHEMA_VERSION, OPT_CONVERGENCE_PROJECT_SCHEMA_VERSION,
                      IRC_PATHS_PROJECT_SCHEMA_VERSION, NEB_PATHS_PROJECT_SCHEMA_VERSION,
                      LOG_INPUT_PROJECT_SCHEMA_VERSION,
                      OPTIMIZATION_FRAMES_PROJECT_SCHEMA_VERSION, OPTIMIZATION_CRITERIA_PROJECT_SCHEMA_VERSION,
                      SKETCH_PROJECT_SCHEMA_VERSION, SOLVATION_PROJECT_SCHEMA_VERSION,
                      STATE_PROJECT_SCHEMA_VERSION, TOPOLOGY_PROJECT_SCHEMA_VERSION,
                      TS_FREQUENCY_PROJECT_SCHEMA_VERSION)
from orcaview.core.block_options import BlockOverride
from orcaview.core._state_methods import EARLIER_RESPONSE_FUNCTIONALS
from orcaview.core.methods import EARLIER_METHODS, PATH_JOBS
from orcaview.core.models import Atom, Bond, CalculationSpec, Molecule
from orcaview.core.provenance import ArtifactRef, Provenance
from orcaview.core.results import DatasetAxis, ResultDataset
from orcaview.core.snapshots import GeometryRef, GeometrySnapshot
from .document import MoleculeDocument


def check_fields(record, names, label):
    if not isinstance(record, dict) or record.keys() != set(names):
        raise ValueError(f"{label} has missing or unknown fields")
    return record


def _fields_for(record, cls):
    return check_fields(record, (f.name for f in fields(cls)), cls.__name__)


def _array(value):
    if not isinstance(value, list):
        raise ValueError("Project array fields must be JSON arrays")
    return value


def read_molecule(record, version):
    keys = [f.name for f in fields(Molecule) if version >= TOPOLOGY_PROJECT_SCHEMA_VERSION or f.name != "bonds_explicit"]
    data = dict(check_fields(record, keys, "Molecule"))
    data["atoms"] = tuple(Atom(**_fields_for(a, Atom)) for a in _array(data["atoms"]))
    if not data["atoms"] and version < EMPTY_DRAFT_PROJECT_SCHEMA_VERSION:
        raise ValueError("A molecule requires at least one atom")
    bond_fields = ("a", "b", "order", "style") if version >= BOND_STYLE_PROJECT_SCHEMA_VERSION else ("a", "b", "order")
    data["bonds"] = tuple(Bond(**check_fields(b, bond_fields, "Bond")) for b in _array(data["bonds"]))
    if version < HYDROGEN_BOND_PROJECT_SCHEMA_VERSION and any(not bond.is_covalent for bond in data["bonds"]):
        raise ValueError("Hydrogen bonds require project schema 13.")
    return Molecule(**data)


def trim_molecule_fields(record, version):
    if version < BOND_STYLE_PROJECT_SCHEMA_VERSION:
        for bond in record["bonds"]:
            del bond["style"]
    if version < TOPOLOGY_PROJECT_SCHEMA_VERSION:
        del record["bonds_explicit"]


_BASE_CALCULATION_FIELDS = ("method", "basis", "job_type", "cores", "maxcore_mb")
_PARAMETER_FIELDS = ("active_electrons", "active_orbitals", "nroots", "reference_functional")
_ADVANCED_FIELDS = ("integral_approximation", "aux_j", "aux_jk", "aux_c", "cabs", "dispersion",
                    "integration_grid", "pno_preset", "relativity", "electron_channel", "wavefunction", "frozen_core")


def has_advanced_settings(spec):
    return (spec.method not in EARLIER_METHODS or spec.basis not in ("def2-SVP", "def2-TZVP", "def2-TZVPP")
            or (spec.reference_functional is not None and spec.reference_functional not in EARLIER_RESPONSE_FUNCTIONALS)
            or any(getattr(spec, key) != getattr(CalculationSpec, key) for key in _ADVANCED_FIELDS))


def has_calculation_parameters(spec):
    return any(getattr(spec, key) is not None for key in _PARAMETER_FIELDS)


def needs_optimization_schema(spec):
    return (spec.opt_convergence != "Auto" or
            (spec.method == "DLPNO-MP2" and (spec.job_type != "SP" or spec.wavefunction != "Auto")))


def needs_frequency_schema(spec):
    return spec.job_type == "OPT_TS_FREQ" or spec.numerical_frequency


def _calculation_fields(version):
    if version >= SOLVATION_PROJECT_SCHEMA_VERSION:
        extra = ("scf_convergence", "input_comments") if version >= INPUT_TEXT_PROJECT_SCHEMA_VERSION else ()
        if version >= OPT_CONVERGENCE_PROJECT_SCHEMA_VERSION:
            extra += ("opt_convergence",)
        if version >= TS_FREQUENCY_PROJECT_SCHEMA_VERSION:
            extra += ("numerical_frequency",)
        return _BASE_CALCULATION_FIELDS + _PARAMETER_FIELDS + _ADVANCED_FIELDS + ("solvation_model", "solvent") + extra
    if version >= ADVANCED_PROJECT_SCHEMA_VERSION:
        return _BASE_CALCULATION_FIELDS + _PARAMETER_FIELDS + _ADVANCED_FIELDS
    if version == STATE_PROJECT_SCHEMA_VERSION:
        return _BASE_CALCULATION_FIELDS + _PARAMETER_FIELDS
    return _BASE_CALCULATION_FIELDS


def write_calculation(spec, version):
    record = {key: getattr(spec, key) for key in _calculation_fields(version)}
    if version >= BLOCK_PROJECT_SCHEMA_VERSION:
        record["block_options"] = [asdict(option) for option in spec.block_options]
    return record


def read_calculation(record, version):
    keys = _calculation_fields(version)
    if version >= BLOCK_PROJECT_SCHEMA_VERSION:
        data = dict(check_fields(record, (*keys, "block_options"), "Calculation settings"))
        data["block_options"] = tuple(BlockOverride(**_fields_for(item, BlockOverride))
                                      for item in _array(data["block_options"]))
        if version >= INPUT_TEXT_PROJECT_SCHEMA_VERSION:
            data["input_comments"] = tuple(_array(data["input_comments"]))
    else:
        data = check_fields(record, keys, "Calculation settings")
    spec = CalculationSpec(**data)
    spec.validate()
    if version < TS_FREQUENCY_PROJECT_SCHEMA_VERSION and needs_frequency_schema(spec):
        raise ValueError("These frequency settings require project schema 20")
    if version < OPT_CONVERGENCE_PROJECT_SCHEMA_VERSION and needs_optimization_schema(spec):
        raise ValueError("These optimization or DLPNO-MP2 reference settings require project schema 15")
    if version < SOLVATION_PROJECT_SCHEMA_VERSION and spec.job_type in PATH_JOBS:
        raise ValueError("Reaction path jobs require schema 6")
    if version < ADVANCED_PROJECT_SCHEMA_VERSION and has_advanced_settings(spec):
        raise ValueError("These calculation settings require schema 4")
    if version == STATE_PROJECT_SCHEMA_VERSION and not has_calculation_parameters(spec):
        raise ValueError("Schema 3 requires calculation settings with method parameters")
    return spec


def _artifact(record):
    return ArtifactRef(**_fields_for(record, ArtifactRef))


def read_log_report(record, version):
    from orcaview.orca.irc import IrcPath, IrcPoint
    from orcaview.orca.geometry_convergence import OptimizationCriterion
    from orcaview.orca.log_input import LogInputSettings
    from orcaview.orca.log_properties import OptimizationFrame
    from orcaview.orca.log_report import LogProperty, LogReport, SpectrumTable
    from orcaview.orca.neb import NebPath, NebPoint
    from orcaview.orca.normal_modes import NormalMode, NormalModeGroup
    introduced = {"normal_modes": NORMAL_MODES_PROJECT_SCHEMA_VERSION,
                  "optimization_frames": OPTIMIZATION_FRAMES_PROJECT_SCHEMA_VERSION,
                  "irc_paths": IRC_PATHS_PROJECT_SCHEMA_VERSION, "neb_paths": NEB_PATHS_PROJECT_SCHEMA_VERSION,
                  "input_settings": LOG_INPUT_PROJECT_SCHEMA_VERSION,
                  "optimization_criteria": OPTIMIZATION_CRITERIA_PROJECT_SCHEMA_VERSION}
    keys = [f.name for f in fields(LogReport) if version >= introduced.get(f.name, 0)]
    data = check_fields(record, keys, "LogReport")
    props = tuple(LogProperty(**_fields_for(p, LogProperty)) for p in _array(data["properties"]))
    tables = []
    for table in _array(data["spectra"]):
        entry = dict(_fields_for(table, SpectrumTable))
        entry["columns"] = tuple(_array(entry["columns"]))
        entry["rows"] = tuple(tuple(_array(row)) for row in _array(entry["rows"]))
        tables.append(SpectrumTable(**entry))
    groups = []
    for raw_group in _array(data.get("normal_modes", [])):
        group = dict(_fields_for(raw_group, NormalModeGroup))
        group["atoms"] = tuple(Atom(**_fields_for(a, Atom)) for a in _array(group["atoms"]))
        modes = []
        for raw_mode in _array(group["modes"]):
            mode = dict(_fields_for(raw_mode, NormalMode))
            mode["displacements"] = tuple(tuple(_array(v)) for v in _array(mode["displacements"]))
            modes.append(NormalMode(**mode))
        group["modes"] = tuple(modes)
        groups.append(NormalModeGroup(**group))
    frames = []
    frame_keys = (f.name for f in fields(OptimizationFrame)
                  if version >= NEB_PATHS_PROJECT_SCHEMA_VERSION or not f.name.startswith("trajectory_"))
    frame_keys = tuple(frame_keys)
    for raw_frame in _array(data.get("optimization_frames", [])):
        frame = check_fields(raw_frame, frame_keys, "OptimizationFrame")
        if version < NEB_PATHS_PROJECT_SCHEMA_VERSION and frame["geometry_line"] is None:
            raise ValueError("Earlier optimization frames require a geometry line")
        frames.append(_read_log_frame(frame, OptimizationFrame))
    irc_paths = _read_log_paths(data.get("irc_paths", []), IrcPath, IrcPoint)
    neb_paths = _read_log_paths(data.get("neb_paths", []), NebPath, NebPoint)
    settings = []
    for raw_input in _array(data.get("input_settings", [])):
        values = dict(_fields_for(raw_input, LogInputSettings))
        if values["calculation"] is not None:
            values["calculation"] = read_calculation(values["calculation"], version)
        settings.append(LogInputSettings(**values))
    criteria = tuple(OptimizationCriterion(**_fields_for(row, OptimizationCriterion))
                     for row in _array(data.get("optimization_criteria", [])))
    return LogReport(_artifact(data["source"]), props, tuple(tables), data["status"],
                     tuple(groups), tuple(frames), irc_paths, neb_paths, tuple(settings), criteria)


def _read_log_frame(record, model):
    frame = dict(record)
    frame["atoms"] = tuple(Atom(**_fields_for(a, Atom)) for a in _array(frame["atoms"]))
    if frame.get("trajectory_source") is not None:
        frame["trajectory_source"] = _artifact(frame["trajectory_source"])
    return model(**frame)


def _read_log_paths(records, path_model, point_model):
    paths = []
    for raw_path in _array(records):
        path = dict(_fields_for(raw_path, path_model))
        path["points"] = tuple(_read_log_frame(_fields_for(point, point_model), point_model)
                               for point in _array(path["points"]))
        path["trajectory_names"] = tuple(_array(path["trajectory_names"]))
        if path.get("iteration_source") is not None:
            path["iteration_source"] = _artifact(path["iteration_source"])
        paths.append(path_model(**path))
    return tuple(paths)


def _provenance(record):
    data = dict(_fields_for(record, Provenance))
    data["parents"] = tuple(_artifact(a) for a in _array(data["parents"]))
    data["parameters"] = tuple(tuple(_array(p)) for p in _array(data["parameters"]))
    return Provenance(**data)


def _ref(record):
    return GeometryRef(**_fields_for(record, GeometryRef))


def _snapshot(record, version):
    keys = (f.name for f in fields(GeometrySnapshot) if version >= SKETCH_PROJECT_SCHEMA_VERSION or f.name != "sketch_xy")
    data = dict(check_fields(record, keys, "GeometrySnapshot"))
    expected_hash = data.pop("content_hash")
    data["ref"] = _ref(data["ref"])
    if data["parent"] is not None:
        data["parent"] = _ref(data["parent"])
    data["molecule"] = read_molecule(data["molecule"], version)
    data["atom_ids"] = tuple(_array(data["atom_ids"]))
    if data.get("sketch_xy") is not None:
        data["sketch_xy"] = tuple(tuple(_array(point)) for point in _array(data["sketch_xy"]))
    data["provenance"] = _provenance(data["provenance"])
    snapshot = GeometrySnapshot(**data)
    if snapshot.content_hash != expected_hash:
        raise ValueError("Geometry content hash verification failed")
    return snapshot


def _axis(record):
    data = dict(_fields_for(record, DatasetAxis))
    if data["ids"] is not None:
        data["ids"] = tuple(_array(data["ids"]))
    return DatasetAxis(**data)


def _dataset(record):
    data = dict(_fields_for(record, ResultDataset))
    data["geometry"] = _ref(data["geometry"])
    data["provenance"] = _provenance(data["provenance"])
    data["axes"] = tuple(_axis(axis) for axis in _array(data["axes"]))
    data["shape"] = tuple(_array(data["shape"]))
    data["quality"] = tuple(_array(data["quality"]))
    if data["array_ref"] is not None:
        data["array_ref"] = _artifact(data["array_ref"])
    if data["values"] is not None:
        data["values"] = tuple(_array(data["values"]))
    return ResultDataset(**data)


def read_document(record, version):
    check_fields(record, ("coordinate_unit", "snapshots", "datasets"), "Document")
    if record["coordinate_unit"] != "angstrom":
        raise ValueError("Project coordinates must be in angstroms")
    return MoleculeDocument.restore(
        tuple(_snapshot(s, version) for s in _array(record["snapshots"])),
        tuple(_dataset(d) for d in _array(record["datasets"])),
    )
