"""Keep deposited PDBx/mmCIF models and alternate coordinates separate."""

from importlib.util import find_spec
from pathlib import Path
import unittest

from orcaview.io.babel_structure import read_babel_structure
from orcaview.io.babel_worker import _single_record
from orcaview.io.mmcif_models import validate_atom_sites


FIXTURES = Path(__file__).with_name("fixtures")
MULTIPLE = (FIXTURES / "pdb_two_models.mmcif").read_text(encoding="utf-8")
ALTERNATES = (FIXTURES / "pdb_alternate_locations.mmcif").read_text(encoding="utf-8")
FIRST = MULTIPLE[:MULTIPLE.index("ATOM 3")] + "#\n"


class MmcifModelTests(unittest.TestCase):
    def test_standard_quoted_wrapped_rows_and_non_atom_text(self):
        _single_record(FIRST, "mmcif")
        with self.assertRaisesRegex(ValueError, "Select a single structure record"):
            _single_record(MULTIPLE, "mmcif")

    def test_model_column_can_precede_other_fields_and_have_quoted_identifiers(self):
        text = """data_valid
loop_
_atom_site.pdbx_PDB_model_num
_atom_site.label_atom_id
"1" 'C 1'
01 "O 1"
#
"""
        validate_atom_sites(text)
        with self.assertRaisesRegex(ValueError, "Select a single structure record"):
            validate_atom_sites(text.replace('01 "O 1"', '2 "O 1"'))
        with self.assertRaisesRegex(ValueError, "Invalid deposited model number"):
            validate_atom_sites(text.replace("01", "zero"))

    def test_rejects_two_alternates_for_same_atom_but_allows_a_sole_alternate(self):
        validate_atom_sites(ALTERNATES[:ALTERNATES.index("ATOM 3")] + "#\n")
        with self.assertRaisesRegex(ValueError, "Select a single alternate conformation"):
            validate_atom_sites(ALTERNATES)

    def test_water_residues_with_distinct_auth_numbers_are_distinct_sites(self):
        header = ALTERNATES[:ALTERNATES.index("ATOM 1")]
        water = (
            "HETATM 1 O O A HOH W 2 . ? 0.0 0.0 0.0 0.80 12.0 ? 1 HOH W O 1\n"
            "HETATM 2 O O B HOH W 2 . ? 1.5 0.0 0.0 0.80 12.0 ? 2 HOH W O 1\n"
            "#\n")
        validate_atom_sites(header + water)
        with self.assertRaisesRegex(ValueError, "Select a single alternate conformation"):
            validate_atom_sites(header + water.replace("? 2 HOH", "? 1 HOH"))

    @unittest.skipUnless(find_spec("openbabel"), "requires Open Babel")
    def test_native_import_keeps_single_model_and_rejects_ambiguous_coordinates(self):
        def read(text):
            return read_babel_structure(text.encode(), "deposited", "mmcif", remove_periodicity=True)
        self.assertEqual([atom.x for atom in read(FIRST).molecule.atoms], [0.0, 1.45])
        with self.assertRaisesRegex(ValueError, "Select a single structure record"):
            read(MULTIPLE)
        with self.assertRaisesRegex(ValueError, "Select a single alternate conformation"):
            read(ALTERNATES)
