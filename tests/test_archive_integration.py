"""Coordinate provenance and command-line integration for the PDB archive."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from orcaview.application.archive_import import open_archive_coordinates
from orcaview.application.structure_import import open_file_format
from orcaview.cli import main
from orcaview.core.provenance import ArtifactRef
from orcaview.io.pdb_archive import PdbDownload, PdbEntry
from orcaview.io.structure_record import StructureRecord
from orcaview.core.models import Atom, Molecule


class ArchiveIntegrationTests(unittest.TestCase):
    def test_archive_import_uses_matching_deposited_bytes_as_evidence(self):
        raw = b"deposited coordinates"
        evidence = ArtifactRef.from_bytes(raw, "mmcif", "https://files.rcsb.org/download/1BNA.cif")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "1bna.mmcif"
            path.write_bytes(raw)
            record = StructureRecord(Molecule("DNA", (Atom("O", 1., 2., 3.),)))
            with patch("orcaview.application.archive_import.read_babel_structure", return_value=record) as read:
                imported = open_archive_coordinates(path, evidence)
                read.assert_called_once_with(raw, "1bna", "mmcif", remove_periodicity=True)
                self.assertEqual(imported.record.auxiliary_sources, (evidence,))
                self.assertEqual(imported.source.path_hint, str(path))
                path.write_bytes(raw + b" edited")
                with self.assertRaisesRegex(ValueError, "changed before opening"):
                    open_archive_coordinates(path, evidence)
                self.assertEqual(read.call_count, 1)

    def test_pdbx_content_is_distinct_from_generic_cif(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "entry.cif"
            path.write_bytes(b"data_1BNA\n_audit_conform.dict_name  mmcif_pdbx.dic\n")
            self.assertEqual(open_file_format(path), "mmcif")
            path.write_bytes(b"data_cell\n_cell_length_a 4.23\n_atom_site_fract_x\n")
            self.assertEqual(open_file_format(path), "cif")

    def test_cli_search_and_download_use_the_archive_service(self):
        entry = PdbEntry("1BNA", "DNA duplex", ("X-RAY DIFFRACTION",), 1.9, 1, 0)
        raw = b"data_1BNA\n"
        source = ArtifactRef.from_bytes(raw, "mmcif", "https://files.rcsb.org/download/1BNA.cif")
        download = PdbDownload("1BNA", "mmcif", source, raw)
        with patch("orcaview.io.pdb_archive.search_entries", return_value=(entry,)) as search, redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["pdb", "search", "--dna", "--limit", "2"]), 0)
            search.assert_called_once_with("", dna_only=True, limit=2)
            self.assertEqual(json.loads(out.getvalue())[0]["entry_id"], "1BNA")
        with TemporaryDirectory() as directory:
            target = Path(directory) / "duplex.mmcif"
            with (patch("orcaview.io.pdb_archive.fetch_entry", return_value=entry),
                  patch("orcaview.io.pdb_archive.download_entry", return_value=download),
                  redirect_stdout(StringIO()) as out):
                self.assertEqual(main(["pdb", "download", "1BNA", "--dna", "--format", "mmcif", "-o", str(target)]), 0)
            self.assertEqual(target.read_bytes(), raw)
            self.assertEqual(json.loads(out.getvalue())["source"]["sha256"], source.sha256)
