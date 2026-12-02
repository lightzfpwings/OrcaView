"""Use the input actually echoed by ORCA to populate the calculation controls."""

from pathlib import Path
from dataclasses import replace
from tempfile import TemporaryDirectory
import unittest

from orcaview.application.project import load_project, save_project
from orcaview.core.block_options import BlockOverride
from orcaview.core.models import CalculationSpec
from orcaview.gui.result_import import read_log_for_input, read_native_session
from orcaview.orca.log_input import log_input_settings, native_continuation_input


def _echo(*lines):
    header = ("INPUT FILE", "==============", "NAME = job.inp")
    entries = [f"| {index}> {line}" for index, line in enumerate((*lines, "****END OF INPUT****"), 1)]
    return "\n".join((*header, *entries)) + "\n"


_COORDINATES = ("* xyz 0 1", "O 0 0 0", "H 0 0 1", "H 0 1 0", "*")
_PRINTED_WATER = """CARTESIAN COORDINATES (ANGSTROEM)
---------------------------------
O 0 0 0
H 0 0 1
H 0 1 0

Total Charge Charge .... 0
Multiplicity Mult .... 1
"""


class LogInputSettingsTests(unittest.TestCase):
    def test_real_log_echo_keeps_settings_comments_and_source_line(self):
        fixture = Path(__file__).resolve().parents[1] / "artifacts/public/validation/ORCA-6.1.1-macOS-arm64/optfreq/job.out"
        text = fixture.read_text(encoding="utf-8")
        setting, = log_input_settings(text)
        self.assertFalse(setting.error)
        self.assertEqual(setting.job, "")
        self.assertEqual((setting.charge, setting.multiplicity), (0, 1))
        self.assertIn("! B3LYP def2-SVP Opt Freq", setting.input_text)
        first_line = text.splitlines()[setting.line - 1]
        self.assertRegex(first_line, r"\|\s+1> # Generated")
        spec = setting.calculation
        self.assertEqual((spec.method, spec.basis, spec.job_type), ("B3LYP", "def2-SVP", "OPT_FREQ"))
        self.assertEqual((spec.cores, spec.maxcore_mb), (1, 500))

    def test_external_structure_uses_only_geometry_and_resources_printed_in_log(self):
        text = _echo('! HF def2-SVP TightSCF SP', '* xyzfile 0 1 "external.xyz"') + _PRINTED_WATER + (
            "* Program running with 6 parallel MPI-processes *\n"
            "NOTE: MaxCore=700 MB was set to SCF,MP2\n")
        setting, = log_input_settings(text)
        self.assertFalse(setting.error)
        self.assertIn('* xyzfile 0 1 "external.xyz"', setting.input_text)
        self.assertEqual((setting.calculation.cores, setting.calculation.maxcore_mb), (6, 700))
        self.assertEqual(setting.calculation.scf_convergence, "TightSCF")

    def test_compound_keeps_native_sections_and_numbered_jobs_distinct(self):
        text = _echo(*_COORDINATES) + "COMPOUND JOB 1\n" + _echo("! HF def2-SVP SP", "%maxcore 500")
        text += _PRINTED_WATER + "COMPOUND JOB 2\n" + _echo("! B3LYP def2-TZVP Opt", "%maxcore 700") + _PRINTED_WATER
        main, first, second = log_input_settings(text)
        self.assertEqual((main.job, first.job, second.job), ("Main job", "Job 1", "Job 2"))
        self.assertIsNone(main.calculation)
        self.assertEqual(first.calculation.method, "HF")
        self.assertEqual(second.calculation.job_type, "OPT")
        self.assertEqual(second.calculation.maxcore_mb, 700)
        self.assertIn("does not specify the process count", first.error)

    def test_unsupported_workflows_keep_raw_and_import_supported_parameters(self):
        for route, block, expected in (("OptTS IRC", "%irc MaxIter 5 end", "OPT_TS"),
                                       ("NEB-TS", '%neb NEB_END_XYZFILE "product.xyz" end', "SP")):
            text = _echo("! HF STO-3G TightSCF " + route, block, "%pal nprocs 4 end",
                         "%maxcore 1024", *_COORDINATES)
            setting, = log_input_settings(text)
            self.assertIn(route, setting.input_text)
            self.assertIn(block, setting.input_text)
            self.assertIn("native input only", setting.error)
            self.assertEqual((setting.calculation.method, setting.calculation.basis,
                              setting.calculation.job_type), ("HF", "STO-3G", expected))
            self.assertEqual((setting.calculation.cores, setting.calculation.maxcore_mb), (4, 1024))

    def test_transition_state_frequency_settings_survive_log_import_and_project_save(self):
        coordinates = "%geom Calc_Hess true end", "%freq ProjectTR true end", *_COORDINATES
        resources = "%pal nprocs 4 end", "%maxcore 1024"
        text = _echo("! HF STO-3G OptTS NumFreq", *coordinates, *resources)
        setting, = log_input_settings(text)
        self.assertFalse(setting.error)
        spec = setting.calculation
        self.assertEqual(spec.job_type, "OPT_TS_FREQ")
        self.assertTrue(spec.numerical_frequency)
        self.assertIn(BlockOverride("freq", "ProjectTR", True), spec.block_options)
        projected, = log_input_settings(_echo("! HF STO-3G OptTS NumFreq IRC", *coordinates, *resources))
        self.assertEqual(projected.calculation, spec)
        self.assertIn("irc", projected.error.casefold())
        with TemporaryDirectory() as tmp:
            source, project = Path(tmp, "ts.out"), Path(tmp, "ts.oview.json")
            source.write_text(text + _PRINTED_WATER + "Number of atoms .... 3\n")
            session = read_native_session(source)
            self.assertEqual(session.calculation, spec)
            session.calculation = CalculationSpec()
            save_project(session, project)
            self.assertEqual(load_project(project).log_report.input_settings, (setting,))

    def test_unknown_does_not_invent_settings_and_truncated_echo_is_ignored(self):
        text = _echo("! UNMAPPED-METHOD def2-SVP SP", *_COORDINATES)
        setting, = log_input_settings(text)
        self.assertIsNone(setting.calculation)
        self.assertTrue(setting.error)
        self.assertIn("UNMAPPED-METHOD", setting.input_text)
        self.assertEqual(log_input_settings(text.split("****END OF INPUT****")[0]), ())
        self.assertEqual(log_input_settings("| 1> ! HF def2-SVP SP\n| 2> ****END OF INPUT****"), ())

    def test_implicit_basis_and_native_end_can_use_printed_input_evidence(self):
        text = _echo("! HF SP", *_COORDINATES[:-1], "end", "  ") + "Your calculation utilizes the basis: def2-SVP\n"
        setting, = log_input_settings(text)
        self.assertEqual((setting.calculation.method, setting.calculation.basis, setting.calculation.cores),
                         ("HF", "def2-SVP", 1))
        self.assertIn("end\n  \n", setting.input_text)
        self.assertIn("does not specify MaxCore", setting.error)

    def test_property_controls_do_not_discard_independent_calculation_parameters(self):
        fixtures = Path(__file__).resolve().parents[1] / "artifacts/public/validation/results-0.1.0a12"
        for path, method, job in (("nmr/water-shield.out", "HF", "SP"), ("raman/water.out", "HF", "FREQ"),
                                  ("tdcd/peroxide.out", "TDA-DFT", "SP")):
            with self.subTest(path=path):
                session = read_log_for_input(fixtures / path)
                spec = session.calculation
                self.assertEqual((spec.method, spec.basis, spec.job_type, spec.scf_convergence),
                                 (method, "def2-SVP", job, "TightSCF"))
                self.assertTrue(session.log_report.input_settings[0].needs_native_input)
                if method == "TDA-DFT":
                    self.assertEqual((spec.nroots, spec.reference_functional), (4, "B3LYP"))
                if job == "FREQ":
                    self.assertTrue(spec.numerical_frequency)

    def test_native_continuation_changes_only_requested_resources_and_geometry(self):
        from orcaview.io.xyz import parse_xyz
        lines = ("! HF def2-SVP Hirshfeld PAL4 Bohrs", "%maxcore 789 # original", *_COORDINATES)
        setting, = log_input_settings(_echo(*lines))
        molecule = parse_xyz("3\nwater\nO 0 0 0\nH 0 0 0.529177210903\nH 0 1 0\n")
        spec = replace(setting.calculation, cores=7, maxcore_mb=1092)
        native = native_continuation_input(setting, molecule, calculation=spec)
        self.assertIn("Hirshfeld", native)
        self.assertNotIn("PAL4", native)
        self.assertIn("%pal nprocs 7 end", native)
        self.assertIn("%maxcore 1092 # original", native)
        self.assertRegex(native, r"H\s+0\.00000000\s+0\.00000000\s+1\.00000000")
        self.assertIsNone(native_continuation_input(replace(setting, input_text=setting.input_text.replace(
            "H 0 0 1", "H(1) 0 0 1")), molecule))

    def test_native_route_and_nested_constraint_leave_other_form_controls_editable(self):
        text = _echo("! HF STO-3G Opt CHELPG MiniPrint", "%pal nprocs 3 end", "%maxcore 777",
                     "%geom", "  Constraints", "    { B 0 1 C }", "  end", "end",
                     "%scf MaxIter 234 end", *_COORDINATES)
        setting, = log_input_settings(text)
        spec = setting.calculation
        self.assertTrue(setting.needs_native_input)
        self.assertEqual((spec.method, spec.basis, spec.job_type, spec.cores, spec.maxcore_mb),
                         ("HF", "STO-3G", "OPT", 3, 777))
        self.assertIn(BlockOverride("scf", "MaxIter", 234), spec.block_options)
        self.assertIn(BlockOverride("output", "PrintLevel", "Mini"), spec.block_options)
        self.assertIn("{ B 0 1 C }", setting.input_text)
        conflict, = log_input_settings(_echo("! B3LYP HF def2-SVP SP", *_COORDINATES))
        self.assertIsNone(conflict.calculation)

    def test_interrupted_optimization_opens_at_its_last_completed_step(self):
        root = Path(__file__).resolve().parents[1]
        full = (root / "artifacts/public/validation/ORCA-6.1.1-macOS-arm64/optfreq/job.out").read_text()
        partial = full[:full.index("FINAL ENERGY EVALUATION AT THE STATIONARY POINT")]
        with TemporaryDirectory() as tmp:
            source = Path(tmp, "interrupted.log")
            source.write_text(partial)
            for reader in (read_native_session, read_log_for_input):
                with self.subTest(reader=reader.__name__):
                    session = reader(source)
                    self.assertEqual(session.calculation.job_type, "OPT_FREQ")
                    last = max(session.log_report.optimization_frames, key=lambda f: f.energy_line)
                    self.assertEqual(last.energy_line, 2196)
                    self.assertEqual(session.molecule.atoms, last.atoms)
                    energy, = (d for d in session.document.records()[1] if d.kind == "energy")
                    self.assertEqual(energy.values, (-76.321265664267,))
                    self.assertEqual(session.document.resolve(energy.geometry).molecule, session.molecule)
