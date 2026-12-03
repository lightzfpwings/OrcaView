"""Headless frame tasks, independent native decks and live CLI cancellation."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from orcaview.core.provenance import ArtifactRef
from orcaview.execution._workspace import stage_attempt, verify_attempt_inputs
from orcaview.orca.native_snapshot import NativeCompanion, NativeInputSnapshot


ROOT = Path(__file__).resolve().parents[1]


class CliExecutionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), ORCAVIEW_CONFIG_DIR=str(self.root))

    def invoke(self, *args, status=0):
        p = subprocess.run([sys.executable, "-B", "-S", "-m", "orcaview", *map(str, args)], cwd=self.root,
                           env=self.env, capture_output=True, timeout=20)
        self.assertEqual(p.returncode, status, p.stderr.decode(errors="replace"))
        return p.stdout

    def test_content_detected_trajectory_creates_an_independent_project(self):
        source = self.root / "renamed.log"
        raw = b"2\nfirst\nH 0 0 0\nH 0 0 1\n2\nsecond\nH 0 0 0\nH 0 0 2\n"
        source.write_bytes(raw)
        project = self.root / "followup.json"
        self.invoke("project", source, "--frame", "2", "--method", "HF", "-o", project)
        preview = self.invoke("preview", project)
        self.assertIn(b" 2.00000000", preview)
        from orcaview.application.project import load_project
        origin = load_project(project).document.head.provenance
        self.assertEqual(dict(origin.parameters)["trajectory_frame"], "2")
        self.assertEqual(origin.parents[0].path_hint, str(source))
        self.invoke("preview", source, "--frame", "3", status=2)
        self.assertEqual(source.read_bytes(), raw)

    def test_native_files_preserve_bytes_resource_evidence_and_require_companions(self):
        raw = b"! HF STO-3G PRINTBASIS PAL4\r\n%maxcore 600\r\n%mdci MaxCore 900 end\r\n* xyzfile 0 1 water.xyz\r\n"
        source = ArtifactRef.from_bytes(raw, "orca-input")
        data = NativeCompanion("water.xyz", (ROOT / "examples/water.xyz").read_bytes())
        with self.assertRaisesRegex(ValueError, "water.xyz"):
            NativeInputSnapshot("custom.inp", raw, source)
        snap = NativeInputSnapshot("custom.inp", raw, source, (data,))
        self.assertEqual((snap.requested_processes, snap.estimated_maxcore_mb), (4, 3600))
        staged = stage_attempt(self.root, "native", snap)
        self.assertEqual((staged / "custom.inp").read_bytes(), raw)
        manifest = json.loads((staged / ".orcaview/input-manifest.json").read_text())
        self.assertNotIn("geometry_ref", manifest)
        self.assertEqual(manifest["native_source"]["sha256"], source.sha256)
        (staged / "water.xyz").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "frozen content"):
            verify_attempt_inputs(staged, snap)

    def test_native_input_echo_and_structured_inp_recovery(self):
        deck = "! HF STO-3G TightSCF SP\n%maxcore 128\n* xyz 0 1\nH 0 0 0\nH 0 0 0.74\n*\n"
        source = self.root / "input.inp"
        source.write_text(deck, encoding="utf-8")
        output = self.invoke("preview", source)
        self.assertIn(b"STO-3G", output)
        self.assertIn(b"%maxcore 128", output)
        real = ROOT / "artifacts/public/validation/ORCA-6.1.1-macOS-arm64/optfreq/job.out"
        restored = self.invoke("native-input", real, "--from-log")
        self.assertIn(b"B3LYP", restored)
        self.assertIn(b"def2-SVP", restored)
        self.assertIn(b" 0.758602", self.invoke("preview", real, "--frame", "1"))
        self.invoke("run", source, "--native", "--cores", "1", "--maxcore", "1", "--orca", source,
                    "--workdir", self.root / "untouched", status=2)
        self.assertFalse((self.root / "untouched").exists())

    @unittest.skipUnless(os.name == "posix", "shell fixture runs on POSIX")
    def test_second_cli_cancels_only_the_live_supervisor_and_lists_retained_files(self):
        engine = self.root / "fake ORCA"
        engine.write_text('#!/bin/sh\nif [ "$1" = --version ]; then echo "Program Version 6.1.1"; exit; fi\n'
                          'echo started > retained.xyz\nsleep 30\n', encoding="utf-8")
        engine.chmod(0o700)
        work = self.root / "attempts"
        cmd = [sys.executable, "-B", "-S", "-m", "orcaview", "run", str(ROOT / "examples/water.xyz"),
               "--cores", "1", "--orca", str(engine), "--workdir", str(work)]
        with subprocess.Popen(cmd, cwd=self.root, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as owner:
            try:
                deadline = time.monotonic() + 10.
                while not list(work.glob("*/retained.xyz")) and time.monotonic() < deadline:
                    time.sleep(.05)
                current, = json.loads(self.invoke("attempts", work))
                self.assertEqual(current["state"], "running")
                attempt = current["attempt_id"]
                cancelling, = json.loads(self.invoke("attempts", work, "--cancel", attempt))
                self.assertEqual(cancelling["state"], "cancelling")
                output, error = owner.communicate(timeout=10)
                self.assertEqual(owner.returncode, 130, error)
                self.assertEqual(json.loads(output)["state"], "cancelled")
                terminal, = json.loads(self.invoke("attempts", work, "--id", attempt, "--artifacts"))
                self.assertTrue(any(a["path"] == "retained.xyz" for a in terminal["artifacts"]))
                self.invoke("attempts", work, "--cancel", attempt, status=2)
            finally:
                if owner.poll() is None:
                    owner.send_signal(signal.SIGINT)
                    owner.wait(timeout=10)
