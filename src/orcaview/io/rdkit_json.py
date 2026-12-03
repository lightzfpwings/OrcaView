"""Read molecule geometry and connectivity from RDKit and CommonChem JSON."""

from dataclasses import dataclass
import json
import re

from orcaview.core._validation import finite_number, integer
from orcaview.core.elements import ELEMENT_BY_NUMBER
from orcaview.core.models import Atom, Bond, Molecule


RDKIT_EXTENSIONS = (".rdkit", ".rdjson", ".rdkitjson", ".commonchem")
_VERSIONS = {"rdkitjson": (10, 11, 12), "commonchem": (10,)}
_HEADER_KEYS = {b'"rdkitjson"', b'"commonchem"'}
_JSON_TOKENS = re.compile(rb'("(?:[^"\\]|\\.)*")(\s*:)?|[\[\]{}]')


def has_rdkit_json_header(raw):
    """Find a top-level format key without parsing the entire file probe."""
    content = raw.removeprefix(b"\xef\xbb\xbf").lstrip()
    if not content.startswith(b"{"):
        return False
    depth = 0
    for match in _JSON_TOKENS.finditer(content):
        token = match[0]
        if token in (b"{", b"["):
            depth += 1
        elif token in (b"}", b"]"):
            depth -= 1
            if depth == 0:
                return False
        elif depth == 1 and match[2] and match[1] in _HEADER_KEYS:
            return True
    return False


def _object(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"RDKit {label} must be a JSON object.")
    return value


def _array(value, label):
    if not isinstance(value, list):
        raise ValueError(f"RDKit {label} must be a JSON array.")
    return value


def _records(value, label):
    return tuple(_object(item, label) for item in _array(value, label))


def _points(record, atom_count):
    conformers = _records(record.get("conformers", []), "conformers")
    if not conformers:
        return 0, tuple((3. * index, 0., 0.) for index in range(atom_count))
    dimensions = [item.get("dim") for item in conformers]
    if any(type(value) is not int or value not in (2, 3) for value in dimensions):
        raise ValueError("Each RDKit conformer must declare dimension 2 or 3.")
    selected = dimensions.index(3) if 3 in dimensions else 0
    dimension = dimensions[selected]
    coordinates = _array(conformers[selected].get("coords"), "conformer coordinates")
    if len(coordinates) != atom_count or any(not isinstance(row, list) or len(row) != dimension for row in coordinates):
        raise ValueError("RDKit conformer coordinates do not match its atom count or dimension.")
    return dimension, tuple(tuple(finite_number(value, "RDKit coordinates") for value in row)
                            + (0.,) * (3 - dimension) for row in coordinates)


def _aromatic_bonds(record, bond_count):
    result = set()
    for extension in _records(record.get("extensions", []), "extensions"):
        if extension.get("name") == "rdkitQueries":
            raise ValueError("A SMARTS query is not a molecular geometry. Export a concrete RDKit molecule instead.")
        if extension.get("name") in ("rdkitRepresentation", "rdkit-representation"):
            for bond in _array(extension.get("aromaticBonds", []), "aromatic bond indices"):
                if type(bond) is not int or not 0 <= bond < bond_count:
                    raise ValueError("RDKit contains an invalid aromatic bond index.")
                result.add(bond)
    return result


def _bond(row, defaults, aromatic):
    indices = _array(row.get("atoms"), "bond atom indices")
    if len(indices) != 2:
        raise ValueError("Each RDKit bond must connect two atoms.")
    order = row.get("bo", row.get("type", defaults.get("bo", defaults.get("type"))))
    if type(order) is not int or order not in (1, 2, 3, 17):
        raise ValueError(f"Unsupported RDKit bond order: {order!r}.")
    if aromatic:
        if order not in (1, 2):
            raise ValueError("An aromatic RDKit bond must have a single or double Kekulé order.")
        return Bond(*indices, 2, "aromatic")
    if order == 17:
        return Bond(*indices, 1, "coordinate_arrow")
    stereo = row.get("stereo", defaults.get("stereo"))
    return Bond(*indices, order, "crossed" if order == 2 and stereo == "either" else "plain")


@dataclass(frozen=True)
class RDKitGeometry:
    molecule: Molecule
    dimension: int
    has_stereo: bool


@dataclass(frozen=True)
class RDKitDocument:
    _molecules: tuple
    _atom_defaults: dict
    _bond_defaults: dict
    record_names: tuple[str, ...]

    def geometry(self, number):
        integer(number, "RDKit molecule number", 1)
        if number > len(self._molecules):
            raise ValueError(f"RDKit molecule number must be between 1 and {len(self._molecules)}.")
        record = self._molecules[number - 1]
        atoms = _records(record.get("atoms"), "atoms")
        bonds = _records(record.get("bonds", []), "bonds")
        dimension, points = _points(record, len(atoms))
        charges = []
        numbers = []
        stereo_unspecified = (None, "unspecified", "unknown", "either")
        has_stereo = any(row.get("stereo", self._bond_defaults.get("stereo")) not in stereo_unspecified for row in bonds)
        for row in atoms:
            atomic_number = row.get("z", self._atom_defaults.get("z", self._atom_defaults.get("Z")))
            if type(atomic_number) is not int or atomic_number not in ELEMENT_BY_NUMBER:
                raise ValueError(f"Unsupported RDKit atomic number: {atomic_number!r}.")
            numbers.append(atomic_number)
            charge = row.get("chg", self._atom_defaults.get("chg", 0))
            integer(charge, "RDKit formal charge")
            charges.append(charge)
            has_stereo |= row.get("stereo", self._atom_defaults.get("stereo")) not in stereo_unspecified
        aromatic = _aromatic_bonds(record, len(bonds))
        charge = sum(charges)
        molecule = Molecule(self.record_names[number - 1], tuple(Atom(ELEMENT_BY_NUMBER[z], *point)
                                                               for z, point in zip(numbers, points)),
                            tuple(_bond(row, self._bond_defaults, index in aromatic)
                                  for index, row in enumerate(bonds)),
                            charge, 1 + (sum(numbers) - charge) % 2, bonds_explicit=True)
        molecule.validate()
        return RDKitGeometry(molecule, dimension, has_stereo)


def parse_rdkit_json(raw, name):
    try:
        data = _object(json.loads(raw.decode("utf-8-sig")), "document")
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("RDKit input must be a UTF-8 molecule JSON file. Export it with RDKit MolToJSON or MolsToJSON.") from exc
    matches = [key for key in _VERSIONS if key in data]
    if len(matches) != 1:
        raise ValueError("RDKit input must have a single rdkitjson or commonchem format header.")
    key, = matches
    header = data[key]
    version = header.get("version") if isinstance(header, dict) else header
    if type(version) is not int or version not in _VERSIONS[key]:
        raise ValueError(f"Unsupported {key} molecule JSON version: {version!r}.")
    molecules = _records(data.get("molecules"), "molecules")
    if not molecules:
        raise ValueError("RDKit input contains no molecules.")
    defaults = _object(data.get("defaults", {}), "defaults")
    names = tuple(item["name"].strip() if isinstance(item.get("name"), str) and item["name"].strip()
                  else (name if len(molecules) == 1 else f"{name} ({index})")
                  for index, item in enumerate(molecules, 1))
    return RDKitDocument(molecules, _object(defaults.get("atom", {}), "atom defaults"),
                         _object(defaults.get("bond", {}), "bond defaults"), names)
