"""Verify RCSB query, coordinate, save and desktop contracts without the network."""

from concurrent.futures import CancelledError
from importlib.util import find_spec
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from orcaview.application import update_tls
from orcaview.io import _pdb_archive_http as transport, pdb_archive as archive


PDB = b"HEADER" + b" " * 56 + b"1BNA\n" + (
    b"ATOM      1  O5'  DC A   1      18.935  34.195  25.617  1.00 64.35           O\nEND\n"
)
MMCIF = b"data_pdb_00001BNA\nloop_\n_atom_site.Cartn_x\n_atom_site.Cartn_y\n_atom_site.Cartn_z\n1.0 2.0 3.0\n"


def entry_json(identifier, *, dna=0, hybrid=0):
    return {"rcsb_id": identifier, "struct": {"title": "Deposited structure"},
            "exptl": [{"method": "X-RAY DIFFRACTION"}],
            "rcsb_entry_info": {"resolution_combined": [2.4, 1.9], "polymer_entity_count_DNA": dna,
                                "polymer_entity_count_nucleic_acid_hybrid": hybrid}}


class PdbArchiveTests(unittest.TestCase):
    def test_lookup_alias_and_dna_filter_metadata(self):
        with patch.object(archive, "request_json", return_value=entry_json("1BNA", dna=2)) as fetch:
            record, = archive.search_entries("PDB_00001bna", dna_only=True)
            self.assertEqual(record.entry_id, "1BNA")
            self.assertEqual(record.resolution, 1.9)
            self.assertEqual(record.dna_entities, 2)
            self.assertEqual(len(record.methods), 1)
            fetch.assert_called_once_with(archive._ENTRY + "1BNA", cancel=None)
        with patch.object(archive, "request_json", return_value=entry_json("1CRN")):
            self.assertEqual(archive.search_entries("1CRN", dna_only=True), ())
        with self.assertRaisesRegex(ValueError, "PDB ID"):
            archive.download_entry("https://host/1bna")

    def test_search_filters_and_batches_metadata_in_search_order(self):
        search_payload = {"result_set": [{"identifier": "1BNA"}, {"identifier": "2BNA"}]}
        metadata = {"data": {"entries": [entry_json("2BNA", dna=1, hybrid=2), entry_json("1BNA", dna=1)]}}
        with patch.object(archive, "request_json", side_effect=(search_payload, metadata)) as fetch:
            results = archive.search_entries("DNA dodecamer", dna_only=True, limit=3)
        search, batch = fetch.call_args_list
        self.assertEqual(search.args[0], archive._SEARCH)
        payload = json.loads(search.args[1]["json"])
        self.assertEqual(payload["request_options"]["paginate"]["rows"], 3)
        self.assertEqual(payload["request_options"]["results_content_type"], ["experimental"])
        self.assertEqual(payload["query"]["logical_operator"], "and")
        self.assertEqual(payload["query"]["nodes"][1]["parameters"]["attribute"],
                         "rcsb_entry_info.polymer_entity_count_DNA")
        self.assertEqual(batch.args[0], archive._GRAPHQL)
        self.assertIn('["1BNA", "2BNA"]', batch.args[1]["query"])
        self.assertEqual([hit.entry_id for hit in results], ["1BNA", "2BNA"])
        self.assertEqual(results[1].hybrid_entities, 2)

    def test_empty_or_unbounded_search_and_bad_responses(self):
        with patch.object(archive, "request_json", return_value={}) as fetch:
            self.assertEqual(archive.search_entries("", dna_only=True), ())
            with self.assertRaises(ValueError):
                archive.search_entries("")
            with self.assertRaises(ValueError):
                archive.search_entries("DNA", limit=26)
            self.assertEqual(fetch.call_count, 1)
        with patch.object(archive, "request_json", return_value={"result_set": [{}]}):
            with self.assertRaises(ValueError):
                archive.search_entries("DNA")

    def test_coordinate_identity_provenance_and_atomic_publish(self):
        for fmt, raw, basename in (("pdb", PDB, "1bna.pdb"), ("mmcif", MMCIF, "1bna.mmcif")):
            with self.subTest(fmt=fmt), TemporaryDirectory() as directory:
                with patch.object(archive, "request", return_value=raw):
                    coordinate = archive.download_entry("1BNA", fmt)
                self.assertEqual(coordinate.filename, basename)
                self.assertEqual(coordinate.source.format, fmt)
                self.assertTrue(coordinate.source.path_hint.startswith(archive._FILES))
                target = Path(directory) / basename
                self.assertEqual(coordinate.save(target), target)
                self.assertEqual(target.read_bytes(), raw)
                from orcaview.core.provenance import ArtifactRef
                self.assertEqual(coordinate.source.sha256, ArtifactRef.from_file(target, fmt).sha256)
                target.write_bytes(b"previous")
                with self.assertRaises(FileExistsError):
                    coordinate.save(target)
                self.assertEqual(target.read_bytes(), b"previous")
                self.assertEqual(list(target.parent.iterdir()), [target])
                coordinate.save(target, overwrite=True)
                self.assertEqual(target.read_bytes(), raw)
                with patch.object(archive, "request", return_value=raw):
                    with self.assertRaisesRegex(ValueError, "match"):
                        archive.download_entry("1CRN", fmt)

    def test_missing_legacy_file_offers_mmcif(self):
        with patch.object(archive, "request", side_effect=transport.PdbNotFound()):
            with self.assertRaisesRegex(ValueError, "Try PDBx/mmCIF"):
                archive.download_entry("1BNA", "pdb")
            with self.assertRaisesRegex(ValueError, "PDB entry not found"):
                archive.download_entry("1BNA", "mmcif")

    def test_transport_cancellation_size_and_json(self):
        cancel = Event()
        cancel.set()
        with patch.object(transport, "urlopen") as fetch:
            with self.assertRaises(CancelledError):
                transport.request(archive._FILES, max_bytes=8, cancel=cancel)
            fetch.assert_not_called()
        with patch.object(transport, "urlopen", return_value=BytesIO(b"oversize")):
            with self.assertRaisesRegex(ValueError, "size limit"):
                transport.request(archive._FILES, max_bytes=7)
        truncated = BytesIO(b"short")
        truncated.length = 6
        with patch.object(transport, "urlopen", return_value=truncated):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                transport.request(archive._FILES, max_bytes=8)
        with patch.object(transport, "urlopen", return_value=BytesIO(b"<html>")):
            with self.assertRaisesRegex(ValueError, "invalid JSON"):
                transport.request_json(archive._SEARCH)
        with patch.object(transport, "urlopen", side_effect=HTTPError(archive._FILES, 404, "", None, None)):
            with self.assertRaises(transport.PdbNotFound):
                transport.request(archive._FILES, max_bytes=8)

    def test_os_certificates_supplement_default_context_without_overriding_user_ca(self):
        context = Mock()
        with patch.object(update_tls.ssl, "create_default_context", return_value=context) as default, \
                patch.object(update_tls.sys, "platform", "darwin"), \
                patch.object(update_tls, "_apple_roots", return_value="apple roots") as roots, \
                patch.object(update_tls.Path, "is_file", return_value=True):
            with patch.dict(os.environ, {}, clear=True):
                self.assertIs(update_tls.tls_context(), context)
            default.assert_called_once_with()
            roots.assert_called_once_with()
            context.load_verify_locations.assert_any_call(cadata="apple roots")
            context.load_verify_locations.assert_any_call(cafile="/etc/ssl/cert.pem")
            context.reset_mock()
            with patch.dict(os.environ, {"SSL_CERT_FILE": "/explicit/root.pem"}, clear=True):
                self.assertIs(update_tls.tls_context(), context)
            context.load_verify_locations.assert_not_called()
            self.assertEqual(roots.call_count, 1)


@unittest.skipUnless(find_spec("PySide6"), "requires Qt")
class PdbArchiveDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.application = QApplication.instance() or QApplication([])

    def wait_for(self, predicate):
        from PySide6.QtTest import QTest
        until = monotonic() + 3
        while not predicate() and monotonic() < until:
            QTest.qWait(10)
        self.assertTrue(predicate(), "The asynchronous dialog operation did not finish.")

    def test_search_then_save_and_open_preserves_deposited_source(self):
        from orcaview.gui import pdb_archive_dialog as dialog_module
        with TemporaryDirectory() as directory, patch.object(archive, "request", return_value=MMCIF):
            coordinate = archive.download_entry("1BNA", "mmcif")
            hit = archive.PdbEntry("1BNA", "DNA duplex", ("X-RAY DIFFRACTION",), 1.9, 1, 0)
            dialog = dialog_module.PdbArchiveDialog()
            dialog.query.setText("DNA dodecamer")
            dialog.dna_only.setChecked(True)
            with patch.object(dialog_module, "search_entries", return_value=(hit,)) as search:
                dialog.search.click()
                self.wait_for(lambda: dialog.download.isEnabled())
            self.assertTrue(search.call_args.kwargs["dna_only"])
            self.assertEqual(dialog.results.item(0, 0).text(), "1BNA")
            output = Path(directory) / "saved"
            with patch.object(dialog_module.QFileDialog, "getSaveFileName", return_value=(str(output), "")), \
                    patch.object(dialog_module, "download_entry", return_value=coordinate) as download:
                dialog.download.click()
                self.wait_for(lambda: dialog.open_path is not None)
            self.assertEqual(download.call_args.args, ("1BNA", "mmcif"))
            self.assertEqual(dialog.open_path, output.with_suffix(".mmcif"))
            self.assertEqual(dialog.open_path.read_bytes(), MMCIF)
            self.assertEqual(dialog.open_source, coordinate.source)

    def test_closing_pending_search_signals_cancellation(self):
        from orcaview.gui import pdb_archive_dialog as dialog_module
        entered, cancelled = Event(), Event()
        def search(query, *, dna_only, cancel):
            entered.set()
            if cancel.wait(2):
                cancelled.set()
            return ()
        dialog = dialog_module.PdbArchiveDialog()
        dialog.query.setText("1BNA")
        with patch.object(dialog_module, "search_entries", side_effect=search):
            dialog.search.click()
            self.wait_for(entered.is_set)
            dialog.reject()
            self.wait_for(cancelled.is_set)
        self.assertIsNone(dialog.open_path)
