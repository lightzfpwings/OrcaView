from concurrent.futures import CancelledError
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest

from orcaview.application.structure_import import (
    open_file_filters, open_file_format, prepare_rdkit_open, read_structure_file, structure_format,
)
from orcaview.core.models import CalculationSpec
from orcaview.io.rdkit_json import has_rdkit_json_header, parse_rdkit_json


# Generated with RDKit 2026.09.3 Chem.MolsToJSON, Compute2DCoords and EmbedMolecule.
COLLECTION = Path(__file__).with_name("fixtures") / "rdkit_collection.rdkit"


class RDKitImportTests(unittest.TestCase):
    def test_generated_collection_preserves_record_names_topology_and_conformers(self):
        prepared = prepare_rdkit_open(COLLECTION)
        self.assertEqual(prepared.record_names, ("Cyclohexane drawing", "Methanol conformers",
                                                 "Benzene aromatic", "Ammonium"))
        first = prepared.select().record
        self.assertEqual(first.molecule.name, "Cyclohexane drawing")
        self.assertEqual(len(first.molecule.bonds), 6)
        self.assertTrue(first.molecule.bonds_explicit)
        self.assertEqual({atom.z for atom in first.molecule.atoms}, {0.})
        self.assertFalse(first.generated_3d or first.optimization_method)

        conformers = json.loads(COLLECTION.read_bytes())["molecules"][1]["conformers"]
        self.assertEqual([item["dim"] for item in conformers], [2, 3])
        methanol = prepared.select(2).record.molecule
        self.assertEqual(len(methanol.atoms), 6)
        self.assertEqual([(atom.x, atom.y, atom.z) for atom in methanol.atoms],
                         [tuple(point) for point in conformers[1]["coords"]])

        benzene = prepared.select(3).record.molecule
        self.assertEqual(len(benzene.atoms), 6)
        self.assertEqual({(edge.order, edge.style) for edge in benzene.bonds}, {(2, "aromatic")})
        ammonium = prepared.select(4).record.molecule
        self.assertEqual((len(ammonium.atoms), ammonium.charge, ammonium.multiplicity), (5, 1, 1))
        with self.assertRaisesRegex(ValueError, "between 1 and 4"):
            prepared.select(5)

    def test_content_probe_and_prepared_selection_do_not_require_rdkit_or_reread(self):
        source = json.loads(COLLECTION.read_bytes())
        raw = b"\xef\xbb\xbf" + json.dumps(source, sort_keys=True).encode()
        self.assertTrue(has_rdkit_json_header(raw))
        self.assertFalse(has_rdkit_json_header(b'{"nested":[{"rdkitjson":{"version":12}}]}'))
        self.assertFalse(has_rdkit_json_header(b'{"note":"\\\"rdkitjson\\\": {}"}'))
        self.assertIn("*.rdkit", open_file_filters())
        with TemporaryDirectory() as folder:
            path = Path(folder) / "水.json"
            path.write_bytes(raw)
            self.assertEqual(open_file_format(path), "rdkit-json")
            self.assertEqual(structure_format(path, raw), "rdkit-json")
            loaded = read_structure_file(path, rdkit_record=2)
            prepared = prepare_rdkit_open(path)
            path.unlink()
            selected = prepared.select(2)
            self.assertEqual(selected.record, loaded.record)
            self.assertEqual(selected.source.sha256, loaded.source.sha256)
            self.assertEqual(loaded.source.format, "rdkit-json")
            cancelled = Event()
            cancelled.set()
            with self.assertRaises(CancelledError):
                prepared.select(1, cancel=cancelled)

    def test_commonchem_versions_and_invalid_atom_or_bond_data(self):
        base = {"commonchem": 10, "molecules": [{"atoms": [{"z": 6}, {"z": 8}],
                                              "bonds": [{"type": 2, "atoms": [0, 1]}],
                                              "conformers": [{"dim": 2, "coords": [[0, 0], [1, 0]]}]}]}
        parameters = (("commonchem", 10), ("commonchem", {"version": 10}),
                      ("rdkitjson", {"version": 10}), ("rdkitjson", {"version": 11}))
        for key, version in parameters:
            data = {key: version, "molecules": base["molecules"]}
            with self.subTest(key=key, version=version):
                geometry = parse_rdkit_json(json.dumps(data).encode(), "Carbon monoxide").geometry(1)
                self.assertEqual((geometry.dimension, geometry.molecule.bonds[0].order), (2, 2))

        for field, replacement, message in (
            ("atoms", [{"z": True}, {"z": 8}], "atomic number"),
            ("bonds", [{"type": 2, "atoms": [0, 5]}], "valid atoms"),
            ("conformers", [{"dim": 2, "coords": [[0, 0], [float('inf'), 2]]}], "RDKit coordinates"),
            ("conformers", [{"dim": 3, "coords": [[0, 0, 0]]}], "atom count"),
            ("extensions", [{"name": "rdkitQueries"}], "SMARTS query"),
        ):
            data = {"commonchem": 10, "molecules": [{**base["molecules"][0], field: replacement}]}
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, message):
                parse_rdkit_json(json.dumps(data).encode(), "Molecule").geometry(1)
        with self.assertRaisesRegex(ValueError, "Unsupported rdkitjson.*version"):
            parse_rdkit_json(b'{"rdkitjson":{"version":99},"molecules":[]}', "Molecule")
        with self.assertRaisesRegex(ValueError, "Export it with RDKit MolToJSON"):
            parse_rdkit_json(b"\x80\x04RDKit binary", "Molecule")

    @unittest.skipUnless(find_spec("openbabel"), "requires Open Babel")
    def test_optional_open_babel_prepares_3d_without_changing_topology(self):
        initial = read_structure_file(COLLECTION)
        optimized = read_structure_file(COLLECTION, optimize_3d=True)
        self.assertTrue(optimized.record.generated_3d)
        self.assertIn(optimized.record.optimization_method, ("MMFF94", "UFF"))
        self.assertEqual(initial.record.molecule.bonds, optimized.record.molecule.bonds)
        self.assertGreater(max(abs(atom.z) for atom in optimized.record.molecule.atoms), .1)
        parameters = dict(optimized.session(CalculationSpec()).document.head.provenance.parameters)
        self.assertEqual(parameters["geometry_optimization"], "Open Babel " + optimized.record.optimization_method)

    @unittest.skipUnless(find_spec("openbabel"), "requires Open Babel")
    def test_coordinate_free_graph_opens_with_planar_layout_without_minimizing(self):
        data = json.loads(COLLECTION.read_bytes())
        del data["molecules"][0]["conformers"]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "graph.rdjson"
            path.write_text(json.dumps(data), encoding="utf-8")
            opened = read_structure_file(path).record
            self.assertEqual(len(opened.molecule.bonds), 6)
            self.assertEqual({atom.z for atom in opened.molecule.atoms}, {0.})
            self.assertGreater(max(abs(atom.y) for atom in opened.molecule.atoms), .5)
            self.assertFalse(opened.generated_3d or opened.optimization_method)


if __name__ == "__main__":
    unittest.main()
