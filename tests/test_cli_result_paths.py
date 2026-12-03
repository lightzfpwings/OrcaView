"""Use the application entry point for report curves, frame provenance and orbital selections."""
import csv
import io
import json
from contextlib import redirect_stdout, redirect_stderr
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from orcaview.cli import main
from test_irc_parser import IRC_LOG
from test_neb_parser import SETUP, REFINED, SADDLE


ROOT = Path(__file__).resolve().parents[1]
ORBITALS = ROOT / "examples/orbitals"


class ResultSelectionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def invoke(self, *args, success=True):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = main([str(arg) for arg in args])
        if success:
            self.assertEqual(rc, 0, err.getvalue())
            return out.getvalue()
        self.assertNotEqual(rc, 0)
        return err.getvalue()

    def test_xyz_contents_and_compound_source_lines(self):
        xyz = self.work / "two.snapshots"
        xyz.write_text("1\nfirst\nHe 0 0 0\n1\nsecond\nHe 2 1 3\n")
        frames = json.loads(self.invoke("results", xyz, "--frames"))
        self.assertEqual([f["comment"] for f in frames], ["first", "second"])
        geometry = self.invoke("results", xyz, "--frame", 2, "--format", "xyz")
        self.assertEqual([float(x) for x in geometry.splitlines()[2].split()[1:]], [2., 1., 3.])
        self.invoke("results", xyz, "--frame", 0, success=False)
        log = ROOT / "artifacts/public/validation/ORCA-6.1.1-macOS-arm64/compound-wb97m2/job.out"
        jobs = json.loads(self.invoke("results", log, "--jobs"))
        self.assertIn("Job 2", [job["job"] for job in jobs])
        rows = list(csv.DictReader(io.StringIO(self.invoke("results", log, "--log-job", "Job 2", "--properties",
                                                          "--format", "csv"))))
        self.assertTrue(rows and all(row["context"].startswith("Job 2") for row in rows))
        self.assertEqual([float(row["value"]) for row in rows if row["label"] == "Final single-point energy"],
                         [-76.468167713548])
        self.invoke("results", log, "--log-job", "missing", success=False)

    def test_curve_inventories_and_coordinate_selection(self):
        for kind, text in (("irc", IRC_LOG), ("neb", SETUP + SADDLE + REFINED)):
            with self.subTest(kind=kind):
                log = self.work / (kind + ".out")
                log.write_text(text)
                curves = json.loads(self.invoke("results", log, "--" + kind))
                points = curves["paths"][0]["points"]
                summary = list(csv.DictReader(io.StringIO(self.invoke("results", log, "--" + kind, "--format", "csv"))))
                self.assertEqual([float(row["energy_Eh"]) for row in summary], [p["energy"] for p in points])
                frames = json.loads(self.invoke("results", log, "--frames"))
                self.assertEqual(len(frames), sum(bool(p["atoms"]) for p in points))
                frame = json.loads(self.invoke("results", log, "--frame", 1))
                self.assertEqual(frame["molecule"]["atoms"], next(p["atoms"] for p in points if p["atoms"]))
                self.assertEqual(dict(frame["provenance"]["parameters"])["energy_line"], str(frames[0]["energy_line"]))

    @unittest.skipUnless(find_spec("numpy"), "requires NumPy")
    def test_original_natural_and_cube_orbital_analysis(self):
        wave = ORBITALS / "OH.molden.input"
        cube = ORBITALS / "water-homo.cube"
        beta = json.loads(self.invoke("wavefunction", "orbitals", wave, "--spin", "beta", "--orbital", "HOMO"))
        self.assertEqual([(r["spin"], r["number"]) for r in beta["rows"]], [("Beta", 3)])
        parts = json.loads(self.invoke("wavefunction", "composition", wave, "--spin", "beta", "--orbital", 3,
                                      "--method", "lowdin", "--group-by", "angular"))
        self.assertAlmostEqual(sum(item["percent"] for item in parts["rows"]), 100.)
        natural = json.loads(self.invoke("wavefunction", "orbitals", wave, "--orbital-set", "natural"))
        self.assertEqual(natural["kind"], "natural")
        self.assertTrue(all(row["energy_Eh"] is None for row in natural["rows"]))
        self.assertEqual(json.loads(self.invoke("wavefunction", "orbitals", cube))["rows"][0]["identifier"], 4)
        self.invoke("wavefunction", "composition", cube, "--field-id", 4, success=False)
        values = json.loads(self.invoke("wavefunction", "composition", cube, "--amplitude", "--field-id", 4))
        self.assertAlmostEqual(sum(row["percent"] for row in values["rows"]), 100.)

    @unittest.skipUnless(find_spec("PySide6"), "requires Qt")
    def test_plot_export_formats_size_and_orbital_images(self):
        log = ROOT / "artifacts/public/validation/ORCA-6.1.1-macOS-arm64/optfreq/job.out"
        for suffix, prefix in (("pdf", b"%PDF"), ("jpg", b"\xff\xd8"), ("bmp", b"BM"), ("png", b"\x89PNG")):
            dest = self.work / ("spectrum." + suffix)
            self.invoke("spectrum", log, "--table", "ir", "--ratio", "16:9", "--scale", 1,
                        "--canvas-width", 721, "--canvas-height", 413, "-o", dest)
            data = dest.read_bytes()
            self.assertTrue(data.startswith(prefix))
            if suffix == "png":
                self.assertEqual(int.from_bytes(data[16:20], "big"), 721)
                self.assertEqual(int.from_bytes(data[20:24], "big"), 413)
        chart = self.work / "optimization.pdf"
        self.invoke("curve", log, chart, "--kind", "optimization", "--relative", "--point", 2)
        self.assertTrue(chart.read_bytes().startswith(b"%PDF"))
        for kind, text in (("irc", IRC_LOG), ("neb", SETUP + SADDLE + REFINED)):
            path = self.work / (kind + ".out")
            path.write_text(text)
            chart = self.work / (kind + ".png")
            self.invoke("curve", path, chart, "--kind", kind, "--width", 400, "--height", 280)
            self.assertEqual(int.from_bytes(chart.read_bytes()[16:20], "big"), 400)
        dest = self.work / "orbital.png"
        args = ("wavefunction", "render", ORBITALS / "OH.molden.input", dest,
                "--surface-quality", "coarse", "--orbital", "HOMO", "--width", 225, "--height", 180)
        self.invoke(*args, "--spin", "alpha")
        alpha = dest.read_bytes()
        self.invoke(*args, "--spin", "beta")
        self.assertNotEqual(dest.read_bytes(), alpha)
        formaldehyde = ORBITALS / "formaldehyde.molden.input"
        self.invoke("wavefunction", "render", formaldehyde, dest, "--nbo", 3, "--surface-quality", "coarse")
        bond = dest.read_bytes()
        self.invoke("wavefunction", "render", formaldehyde, dest, "--surface-esp", "--spacing", .4)
        self.assertNotEqual(dest.read_bytes(), bond)
        self.invoke("wavefunction", "render", formaldehyde, dest, "--nbo", 999, success=False)
