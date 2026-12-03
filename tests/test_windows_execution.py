"""The Windows Job Object contains the driver and descendants on normal exit, cancellation and timeout."""

from contextlib import ExitStack
from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest.mock import patch

from orcaview.application.session import Session
from orcaview.core.models import CalculationSpec
from orcaview.core.tasks import ResourceBudget
from orcaview.execution import LocalOrcaRunner
from orcaview.execution._process import launch
from orcaview.orca.input import freeze_input


@unittest.skipUnless(os.name == "nt", "requires native Windows process and filesystem handles")
class WindowsExecutionTests(unittest.TestCase):
    def test_native_probe_staging_and_process_tree(self):
        with TemporaryDirectory(prefix="OrcaView Win 路径 ") as temporary, ExitStack() as stack:
            root = Path(temporary)
            script = root / "fixture driver.py"
            control = root / "scenario"
            script.write_text(
                "import subprocess, sys, time\nfrom pathlib import Path\n"
                "if sys.argv[1] == '--version':\n"
                "    print('Program Version 6.1.1'); sys.exit(2)\n"
                "assert '* xyz' in Path(sys.argv[1]).read_text()\n"
                "scenario = Path(__file__).with_name('scenario').read_text()\n"
                "if scenario == 'finished-child':\n"
                "    subprocess.run([sys.executable, '-c', 'pass'], check=True)\n"
                "if scenario in ('wait', 'orphan'):\n"
                "    child = subprocess.Popen([sys.executable, '-c', "
                "\"import time; from pathlib import Path; Path('ready').touch(); time.sleep(120)\"])\n"
                "    if scenario == 'wait': child.wait()\n"
                "print('ORCA TERMINATED NORMALLY')\n", encoding="utf-8")
            def launch_driver(args, cwd, output, env=None):
                return launch([args[0], str(script), *args[1:]], cwd, output, env)
            for name in ("runner", "traversal"):
                stack.enter_context(patch("orcaview.execution." + name + ".launch", launch_driver))
            snapshot = freeze_input(Session().document.head, CalculationSpec(cores=1, maxcore_mb=128))
            runner = LocalOrcaRunner(root / "attempts", budget=ResourceBudget(1, 1, 128))
            stack.callback(runner.close)
            for scenario, expected in (("success", "succeeded"), ("finished-child", "succeeded"),
                                       ("orphan", "needs_review"), ("cancel", "cancelled"), ("timeout", "failed")):
                with self.subTest(scenario=scenario):
                    control.write_text("wait" if scenario in ("cancel", "timeout") else scenario)
                    attempt = runner.start(snapshot, Path(sys.executable),
                                           timeout_seconds=1.0 if scenario == "timeout" else 20.)
                    if scenario == "cancel":
                        deadline = monotonic() + 10.
                        while not (attempt.directory / "ready").exists() and monotonic() < deadline:
                            sleep(.05)
                        self.assertTrue((attempt.directory / "ready").exists(), runner.get(attempt.attempt_id))
                        self.assertTrue(runner.cancel(attempt.attempt_id))
                    result = runner.wait(attempt.attempt_id, timeout=30.)
                    self.assertEqual(result.state, expected, result.error)
                    self.assertEqual(result.tool_version, "6.1.1")
                    if scenario == "timeout":
                        self.assertEqual(result.error.code, "timeout")
                    if scenario == "orphan":
                        self.assertEqual(result.error.code, "lingering_processes")
                    self.assertEqual((attempt.directory / "job.inp").read_bytes(), snapshot.input_bytes)
