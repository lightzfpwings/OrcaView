import contextlib
from dataclasses import replace
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from orcaview.application.project import load_project, save_project
from orcaview.application.session import Session
from orcaview.cli import main
from orcaview.core.block_options import BlockOverride
from orcaview.core.models import Atom, Bond, CalculationSpec, Molecule
from orcaview.orca.input import freeze_input, render_input


class PreviewTextTests(unittest.TestCase):
    def test_keyword_case_in_preview_catalog_cli_and_saved_settings(self):
        session = Session()
        text = session.apply_input_preview(session.input_text().replace("B3LYP", "r2sCaN Smd(dMsO)"))
        self.assertIn("r2SCAN", text)
        self.assertIn("SMD(DMSO)", text)
        self.assertEqual((session.calculation.method, session.calculation.solvent), ("R2SCAN", "dmso"))
        self.assertEqual(Session().apply_input_preview(text), text)
        native = freeze_input(session.document.head, session.calculation)
        self.assertEqual(native.input_text, text)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "project.oview.json"
            save_project(session, path)
            data = json.loads(path.read_text())
            data["software_version"] = "0.1.0a85"
            data["calculation"]["solvent"] = "DmSo"
            path.write_text(json.dumps(data))
            saved = load_project(path)
            self.assertEqual(saved.input_text(), text)
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(["preview", str(path), "--method", "LibXC(revPBE)", "--solvation", "C-PCM",
                                       "--solvent", "ch2CL2"]), 0)
            self.assertIn("LibXC(revPBE)", stdout.getvalue())
            self.assertIn("CPCM(CH2Cl2)", stdout.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(main(["methods", "GFN2-xTB", "--solvation", "ddCOSMO", "--solvent", "Water"]), 0)
        self.assertIn("ddCOSMO, CPCM-X", stdout.getvalue())
        self.assertIn("Solvent  Water,", stdout.getvalue())
        self.assertIn("CH2Cl2", stdout.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(main(["preview", "--method", "TD-DFT", "--reference-functional", "revPBE"]), 0)
        self.assertIn("revPBE", stdout.getvalue())

    def test_geometry_presets_set_the_job_and_preserve_explicit_opt_and_block_settings(self):
        cases = (
            ("loose opt", "OPT", "LooseOpt", "LooseOpt"),
            ("normalOPT", "OPT", "NormalOpt", "NormalOpt"),
            ("SP tIgHtOpT", "OPT", "TightOpt", "TightOpt"),
            ("very TIGHT opt FREQ", "OPT_FREQ", "VeryTightOpt", "VeryTightOpt Freq"),
            ("tIgHt Opt\n! Opt Freq", "OPT_FREQ", "Opt TightOpt", "Opt TightOpt Freq"),
            ("very tightOPT OptTS", "OPT_TS", "VeryTightOpt", "OptTS VeryTightOpt"),
        )
        for raw, job, preset, route in cases:
            with self.subTest(raw=raw):
                session = Session()
                text = session.input_text().replace(" SP\n", " " + raw + "\n")
                text += "%geom Convergence loose TolRMSG 2e-5 end\n# Keep tight opt in this note\n"
                head = session.document.head
                normalized = session.apply_input_preview(text)
                self.assertIs(session.document.head, head)
                self.assertEqual((session.calculation.job_type, session.calculation.opt_convergence), (job, preset))
                self.assertIn("! B3LYP def2-SVP " + route + "\n", normalized)
                self.assertIn("  Convergence loose\n  TolRMSG 2e-05", normalized)
                self.assertIn("# Keep tight opt in this note\n", normalized)
                self.assertEqual(freeze_input(head, session.calculation).input_text, normalized)
                self.assertEqual(Session().apply_input_preview(normalized), normalized)
        numerical = Session(calculation=CalculationSpec(method="RI-MP2"))
        result = numerical.apply_input_preview(numerical.input_text().replace("SP\n", "tight OPT NumFreq\n"))
        self.assertIn(" TightOpt NumFreq\n", result)
        self.assertEqual(numerical.calculation.job_type, "OPT_FREQ")

    def test_pno_and_scf_spelling_is_contextual_and_invalid_edits_are_atomic(self):
        session = Session(calculation=CalculationSpec(method="DLPNO-CCSD(T)"))
        original = session.input_text()
        for level in ("Loose", "Normal", "Tight"):
            result = session.apply_input_preview(original + f"!{level.upper()} pNo Very tight ScF")
            self.assertIn(f" {level}PNO VeryTightSCF SP\n", result)
            self.assertEqual((session.calculation.pno_preset, session.calculation.scf_convergence),
                             (level + "PNO", "VeryTightSCF"))
        committed = session.calculation
        for text, error in (
            (original + "! tight pno normalpno", "Conflicting input keywords"),
            (original + "! tightpno\n! Tight PNO", "Duplicate ! keyword: TightPNO"),
            (original + "! tight\n! PNO", "Unsupported or conflicting"),
            (original + "! verytightpno", "verytightpno"),
            (Session().input_text() + "! tight pno", "B3LYP does not support PNO"),
            (Session().input_text() + "! looseopt tightOPT", "Conflicting input keywords"),
            (Session().input_text() + "! tigthopt", "tigthopt"),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, error):
                session.apply_input_preview(text)
            self.assertIs(session.calculation, committed)

    def test_closed_shell_local_mp2_accepts_geometry_and_pno_presets_together(self):
        session = Session(calculation=CalculationSpec(method="DLPNO-MP2"))
        original = session.input_text()
        text = session.apply_input_preview(original.replace("SP\n", "rhf tight opt tight PNO NumFreq\n"))
        spec = session.calculation
        self.assertEqual((spec.job_type, spec.opt_convergence, spec.pno_preset), ("OPT_FREQ", "TightOpt", "TightPNO"))
        self.assertIn("DLPNO-MP2 def2-SVP def2-SVP/C RHF TightPNO TightOpt NumFreq", text)
        self.assertEqual(Session().apply_input_preview(text), text)
        radical = replace(session.molecule, charge=1, multiplicity=2)
        with self.assertRaisesRegex(ValueError, "closed-shell"):
            render_input(radical, replace(spec, wavefunction="Auto"))
        with self.assertRaisesRegex(ValueError, "reference wavefunction"):
            render_input(session.molecule, replace(spec, wavefunction="UHF"))
        self.assertIn(" UHF TightPNO SP\n", render_input(radical, replace(spec, job_type="SP", opt_convergence="Auto",
                                                                          wavefunction="UHF")))

    def test_cli_projects_keep_the_native_optimization_keywords_on_reopen(self):
        with TemporaryDirectory() as tmp:
            project, output = Path(tmp, "optimized.oview.json"), Path(tmp, "optimized.inp")
            for preset, emitted in (("very TIGHT opt", "VeryTightOpt"), ("Opt TightOpt", "Opt TightOpt")):
                self.assertEqual(main(["project", "--new", "water", "--job", "OPT_FREQ", "--opt-convergence", preset,
                                       "-o", str(project)]), 0)
                self.assertEqual(json.loads(project.read_text())["schema_version"], 15)
                loaded = load_project(project)
                self.assertEqual(loaded.calculation.opt_convergence, emitted)
                self.assertEqual(main(["preview", str(project), "-o", str(output)]), 0)
                self.assertEqual(output.read_text(), loaded.input_text())
                self.assertIn(f" {emitted} Freq\n", loaded.input_text())
            self.assertEqual(main(["preview", str(project), "--job", "SP", "-o", str(output)]), 0)
            self.assertIn("! B3LYP def2-SVP SP\n", output.read_text())
            self.assertEqual(main(["project", "--new", "water", "--job", "OPT", "--set", "geom.Convergence=tight",
                                   "-o", str(project)]), 0)
            legacy = json.loads(project.read_text())
            self.assertEqual(legacy["schema_version"], 5)
            self.assertNotIn("opt_convergence", legacy["calculation"])
            self.assertIn("  Convergence tight\n", load_project(project).input_text())
            self.assertEqual(main(["project", "--new", "water", "--method", "DLPNO-MP2", "--job", "OPT",
                                   "-o", str(project)]), 0)
            current = json.loads(project.read_text())
            self.assertEqual((current["schema_version"], load_project(project).calculation.opt_convergence), (15, "Auto"))
            current["schema_version"] = 14
            del current["calculation"]["opt_convergence"]
            project.write_text(json.dumps(current))
            with self.assertRaisesRegex(ValueError, "schema 15"):
                load_project(project)

    def test_print_and_autostart_round_trip_from_keywords_blocks_and_cli(self):
        session = Session()
        original = session.input_text()
        head = session.document.head
        settings = (BlockOverride("output", "PrintLevel", "Mini"), BlockOverride("scf", "AutoStart", False))
        text = session.apply_input_preview("!mInIpRiNt\n!NOAUTOSTART\n" + original)
        self.assertIn(" MiniPrint NoAutoStart ", text)
        self.assertEqual(session.calculation.block_options, settings)
        blocks = "%output PrintLevel mini end\n%scf AutoStart = FaLsE end\n"
        self.assertEqual(session.apply_input_preview(blocks + original), text)
        self.assertIs(session.document.head, head)
        with TemporaryDirectory() as tmp:
            project, out = Path(tmp, "water.oview.json"), Path(tmp, "water.inp")
            save_project(session, project)
            self.assertEqual(load_project(project).input_text(), text)
            self.assertEqual(main(["preview", str(project), "--set", "output.PrintLevel=Huge",
                                   "--set", "scf.AutoStart=true", "-o", str(out)]), 0)
            result = out.read_text()
            self.assertIn(" AutoStart ", result)
            self.assertIn("%output\n  PrintLevel Huge\nend", result)
            self.assertNotIn("MiniPrint", result)
        self.assertEqual(session.apply_input_preview(original), original)
        self.assertEqual(session.calculation.block_options, ())

    def test_print_and_autostart_follow_orca_input_priority(self):
        session = Session()
        original = session.input_text()
        for level in ("Mini", "Small", "Normal", "Large", "Nothing", "Maxi", "Huge", "Debug"):
            result = session.apply_input_preview(f"%output PrintLevel {level} end\n" + original)
            self.assertEqual(session.calculation.block_options, (BlockOverride("output", "PrintLevel", level),))
            self.assertEqual(session.apply_input_preview(result), result)
        for flags in ("NormalPrint LargePrint AutoStart NoAutoStart", "NoAutoStart AutoStart LargePrint NormalPrint"):
            result = session.apply_input_preview(original + "! " + flags)
            self.assertIn(" NormalPrint NoAutoStart ", result)
        blocks = "%output PrintLevel Large end\n%scf AutoStart false AutoStart true end\n"
        result = session.apply_input_preview(blocks + original + "!NoAutoStart MiniPrint")
        self.assertIn(" LargePrint AutoStart ", result)
        self.assertNotIn("%output", result)

    def test_miniprint_spelling_preserves_mini_basis_and_invalid_drafts_are_atomic(self):
        session = Session()
        original = session.input_text().replace("def2-SVP", "MINI")
        text = session.apply_input_preview(original + "! MiniPrint")
        self.assertEqual(session.calculation.basis, "MINI")
        self.assertIn(" MINI MiniPrint ", text)
        for invalid, reason in ((original + "! mini print", "MiniPrint as one word"),
                                (text + "! miniprint", "Duplicate ! keyword"),
                                (original + "%output PrintLevel MiniPrint end", "Allowed values"),
                                (original + "%scf AutoStart perhaps end", "true or false")):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                session.apply_input_preview(invalid)
            self.assertEqual(session.input_text(), text)

    def test_compact_input_syncs_and_survives_save_reload_and_cli(self):
        session = Session()
        raw = """! opt  PBE0  def2-tzvp TightSCF
! freq SMD(WATER) PAL8
%maxcore=3072
%scf MaxIter 220; # first note # TolE 1E-9 end
* XYZ 0 1
o 0 0 0
h .8 0 .6
H -.8 0 .6
*
"""
        text = session.apply_input_preview(raw)
        spec = session.calculation
        self.assertEqual((spec.method, spec.basis, spec.job_type, spec.cores, spec.maxcore_mb),
                         ("PBE0", "def2-TZVP", "OPT_FREQ", 8, 3072))
        self.assertEqual((spec.solvation_model, spec.solvent, spec.scf_convergence), ("SMD", "water", "TightSCF"))
        self.assertEqual(set(spec.block_options), {BlockOverride("scf", "MaxIter", 220), BlockOverride("scf", "TolE", 1e-9)})
        self.assertEqual(spec.input_comments, ("first note",))
        self.assertIn("  H   0.80000000  0.00000000  0.60000000\n", text)
        self.assertEqual(session.input_text(), text)
        with TemporaryDirectory() as tmp:
            project, out = Path(tmp, "edited.oview.json"), Path(tmp, "normalized.inp")
            with patch("sys.stdin", io.StringIO(raw)), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["project", "--edit-input", "-", "-o", str(project)]), 0)
            saved = load_project(project)
            self.assertEqual((saved.calculation, saved.input_text()), (spec, text))
            self.assertEqual(main(["preview", str(project), "-o", str(out)]), 0)
            self.assertEqual(out.read_text(), text)
            with patch("sys.stdin", io.StringIO(raw.replace("PBE0", "PBE0 mystery"))), contextlib.redirect_stderr(io.StringIO()):
                self.assertNotEqual(main(["preview", "--edit-input", "-", "-o", str(out)]), 0)
            self.assertEqual(out.read_text(), text)

    def test_coordinate_precision_and_atom_identity_survive_edits_and_reordering(self):
        atoms = (Atom("O", 0., 0., .123456789876), Atom("H", .76543210987, 0., .6), Atom("H", -.76, 0., .6))
        session = Session(molecule=Molecule("Water", atoms, (Bond(0, 1), Bond(0, 2)), bonds_explicit=True))
        initial = session.document.head
        text = session.apply_input_preview(session.input_text().replace("nprocs 16", "nprocs 24"))
        self.assertIs(session.document.head, initial)
        lines = text.splitlines()
        lines[-4:-1] = [lines[-2], lines[-4], lines[-3].replace("0.60000000", "0.68")]
        session.apply_input_preview("\n".join(lines))
        edited = session.document.head
        self.assertEqual(edited.atom_ids, tuple(initial.atom_ids[i] for i in (2, 0, 1)))
        self.assertEqual(edited.molecule.atoms, (atoms[2], atoms[0], replace(atoms[1], z=.68)))
        self.assertEqual(edited.molecule.bonds, (Bond(1, 2), Bond(1, 0)))
        self.assertEqual(edited.ref.revision, initial.ref.revision + 1)
        with self.assertRaises(ValueError):
            session.apply_input_preview(text, expected=initial.ref)

    def test_invalid_input_is_atomic_and_identifies_unsupported_text(self):
        session = Session()
        head, spec, original = session.document.head, session.calculation, session.input_text()
        for bad, reason in ((original.replace("B3LYP", "B3LYP UnknownSCF"), "unknownscf"),
                            (original.replace("nprocs 16", "nprocs 0"), "positive"),
                            (original.replace("* xyz", "%scf\n MaxIter 240\n* xyz"), "end"),
                            (original.replace("* xyz 0 1", "* xyz -1 1"), "multiplicity"),
                            (original.replace("SP", "Freq NumFreq"), "Conflicting")):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                session.apply_input_preview(bad)
            self.assertIs(session.document.head, head)
            self.assertIs(session.calculation, spec)

    def test_method_recipes_and_explicit_numeric_frequency_options_round_trip(self):
        specs = (CalculationSpec(method="TD-DFT", reference_functional="PBE0", nroots=3),
                 CalculationSpec(method="MR-EOM", active_electrons=2, active_orbitals=2, nroots=2),
                 CalculationSpec(job_type="OPT_FREQ", block_options=(BlockOverride("freq", "Increment", .003),)),
                 CalculationSpec(method="RI-MP2", job_type="OPT_FREQ"),
                 CalculationSpec(solvation_model="SMD", solvent="ethyl acetate"))
        for spec in specs:
            with self.subTest(spec=spec):
                session = Session()
                raw = render_input(session.molecule, spec)
                self.assertEqual(session.apply_input_preview(raw), raw)
                self.assertEqual(session.calculation, spec)

    def test_transition_state_and_frequency_keywords_share_one_job(self):
        for method, keyword in (("B3LYP", "Freq"), ("B3LYP-D4", "AnFreq"), ("r2SCAN-3c", "NumFreq")):
            with self.subTest(method=method, keyword=keyword):
                session = Session(calculation=CalculationSpec(method=method))
                raw = session.input_text().replace(" SP\n", f" OptTS TightOpt {keyword}\n")
                raw = raw.replace("* xyz", "%geom Calc_Hess true end\n%freq ProjectTR true end\n* xyz")
                normalized = session.apply_input_preview(raw)
                expected = "NumFreq" if keyword == "NumFreq" else "Freq"
                self.assertIn(f" OptTS TightOpt {expected}\n", normalized)
                self.assertIn("%geom\n  Calc_Hess true\nend\n%freq\n  ProjectTR true\nend", normalized)
                spec = session.calculation
                self.assertEqual((spec.job_type, spec.opt_convergence), ("OPT_TS_FREQ", "TightOpt"))
                self.assertEqual(spec.numerical_frequency, keyword == "NumFreq")
                self.assertEqual(Session().apply_input_preview(normalized), normalized)
                with self.assertRaisesRegex(ValueError, "Conflicting job keywords"):
                    session.apply_input_preview(raw.replace("OptTS", "Opt OptTS"))
                self.assertEqual(session.calculation, spec)

    def test_save_and_override_transition_state_frequency_job(self):
        session = Session(calculation=CalculationSpec(job_type="OPT_TS_FREQ", numerical_frequency=True))
        with TemporaryDirectory() as tmp:
            project, output = Path(tmp, "ts.oview.json"), Path(tmp, "ts.inp")
            save_project(session, project)
            payload = json.loads(project.read_text())
            self.assertEqual(payload["schema_version"], 20)
            self.assertEqual(load_project(project).calculation, session.calculation)
            self.assertEqual(main(["preview", str(project), "--job", "OPT_TS", "-o", str(output)]), 0)
            self.assertIn(" OptTS\n", output.read_text())
            payload["schema_version"] = 19
            del payload["calculation"]["numerical_frequency"]
            project.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "schema 20"):
                load_project(project)


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from orcaview.gui.main_window import MainWindow
except ImportError:
    QApplication = None


@unittest.skipUnless(QApplication, "Requires PySide6")
class PreviewWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = MainWindow()
        self.window.show()
        self.app.processEvents()
        self.editor = self.window.input_preview

    def tearDown(self):
        with patch.object(self.window, "_guard_discard", return_value=True):
            self.window.close()

    def test_optimization_and_pno_controls_follow_preview_edits_and_job_changes(self):
        w, editor = self.window, self.editor
        opt = w.opt_convergence
        self.assertTrue(w.method_form.isRowVisible(opt))
        opt.setCurrentIndex(opt.findData("TightOpt"))
        self.assertIn(" TightOpt\n", editor.toPlainText())
        editor.setFocus()
        editor.setPlainText(editor.toPlainText().replace("TightOpt", "Opt very tight opt FREQ"))
        QTest.keyClick(editor, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertEqual((w.job.currentData(), opt.currentData()), ("OPT_FREQ", "Opt VeryTightOpt"))
        self.assertIn(" Opt VeryTightOpt Freq\n", editor.toPlainText())
        w.job.setCurrentIndex(w.job.findData("OPT_TS"))
        self.assertIn(" OptTS VeryTightOpt\n", editor.toPlainText())
        w.job.setCurrentIndex(w.job.findData("SP"))
        self.assertFalse(w.method_form.isRowVisible(opt))
        self.assertEqual(w.session.calculation.opt_convergence, "Auto")
        source = Session(calculation=CalculationSpec(method="DLPNO-CCSD(T)")).input_text()
        editor.setFocus()
        editor.setPlainText(source + "!TIGHT pno Tight sCf")
        QTest.keyClick(editor, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertTrue(w.method_form.isRowVisible(w.pno_preset))
        self.assertEqual((w.pno_preset.currentData(), w.scf_convergence.currentData()), ("TightPNO", "TightSCF"))
        w.pno_preset.setCurrentIndex(w.pno_preset.findData("LoosePNO"))
        self.assertIn(" LoosePNO TightSCF SP\n", editor.toPlainText())

    def test_input_task_menu_and_preview_support_transition_state_frequencies(self):
        w, editor = self.window, self.editor
        w.job.setCurrentIndex(w.job.findData("OPT_TS"))
        w.opt_convergence.setCurrentIndex(w.opt_convergence.findData("TightOpt"))
        w.job.setCurrentIndex(w.job.findData("OPT_TS_FREQ"))
        self.assertIn(" OptTS TightOpt Freq\n", editor.toPlainText())
        self.assertIn(("geom", "HESS_Modification"), w.block_options.options)
        self.assertIn(("freq", "ProjectTR"), w.block_options.options)
        editor.setFocus()
        editor.setPlainText(editor.toPlainText().replace(" Freq\n", " NumFreq\n"))
        QTest.keyClick(editor, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertEqual(w.job.currentData(), "OPT_TS_FREQ")
        self.assertTrue(w.method_form.isRowVisible(w.method_hint))
        self.assertIn(("freq", "Increment"), w.block_options.options)
        w.cores.setValue(4)
        self.assertIn(" OptTS TightOpt NumFreq\n", editor.toPlainText())
        w.job.setCurrentIndex(w.job.findData("OPT_TS"))
        self.assertIn(" OptTS TightOpt\n", editor.toPlainText())
        self.assertFalse(w.method_form.isRowVisible(w.method_hint))
        self.assertTrue(w.export_button.isEnabled())

    def test_input_tab_and_block_controls_agree_on_print_and_autostart(self):
        w, editor = self.window, self.editor
        original = editor.toPlainText()
        editor.setFocus()
        editor.setPlainText(original + "!miniprint noautostart\n")
        QTest.keyClick(editor, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertTrue(w.export_button.isEnabled())
        panel = w.block_options
        panel.toggle.setChecked(True)
        for block in ("output", "scf"):
            panel.groups[block].toggle.setChecked(True)
        level = panel.groups["output"].fields["PrintLevel"]
        restart = panel.groups["scf"].fields["AutoStart"]
        self.assertEqual((level.currentData(), restart.currentData()), ("Mini", "false"))
        level.setCurrentIndex(level.findData("Normal"))
        restart.setCurrentIndex(restart.findData("true"))
        self.assertIn(" NormalPrint AutoStart ", editor.toPlainText())
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "settings.inp")
            with patch("orcaview.gui.main_window.QFileDialog.getSaveFileName", return_value=(str(path), "")):
                w.export_input()
            self.assertEqual(path.read_text(), editor.toPlainText())
        panel.groups["output"].reset.click()
        self.assertIn(" AutoStart ", editor.toPlainText())
        panel.groups["scf"].reset.click()
        self.assertEqual(editor.toPlainText(), original)

    def test_leave_updates_visible_controls_and_normalizes_once(self):
        w, editor = self.window, self.editor
        self.assertFalse(editor.isReadOnly())
        self.assertTrue(w.output_summary.isReadOnly())
        head = w.session.document.head
        editor.setFocus()
        inside = editor.viewport().mapTo(w, editor.viewport().rect().center())
        QTest.mouseMove(w.windowHandle(), inside)
        text = editor.toPlainText().replace("B3LYP", "pbe0").replace("Opt", "opt freq").replace("nprocs 16", "NPROCS   8")
        editor.setPlainText(text.replace("* xyz", "%scf MaxIter 240 end\n* xyz"))
        self.assertEqual(w.cores.value(), 16)
        QTest.mouseMove(w.windowHandle(), w.viewport.mapTo(w, w.viewport.rect().center()))
        self.app.processEvents()
        self.assertEqual((w.method.currentText(), w.job.currentData(), w.cores.value()), ("PBE0", "OPT_FREQ", 8))
        self.assertEqual(w.block_options.drafts["scf", "MaxIter"], "240")
        self.assertIs(w.session.document.head, head)
        self.assertEqual(editor.toPlainText(), w.session.input_text())
        self.assertFalse(editor.pending)
        w.maxcore.setValue(2048)
        self.assertIn("%maxcore 2048", editor.toPlainText())

    def test_tab_applies_geometry_and_can_correct_an_invalid_inspector(self):
        w, editor = self.window, self.editor
        source = editor.toPlainText()
        w.charge.setValue(-1)
        self.assertFalse(w.export_button.isEnabled())
        editor.setFocus()
        editor.setPlainText(source)
        QTest.keyClick(editor, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertTrue(w.export_button.isEnabled())
        self.assertEqual(w.charge.value(), 0)
        line = next(row for row in source.splitlines() if row.startswith("  C "))
        columns = line.split()
        columns[1] = "1.234567891"
        editor.setFocus()
        editor.setPlainText(source.replace(line, " ".join(columns), 1))
        QTest.keyClick(editor, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertEqual(w.session.molecule.atoms[0].x, 1.234567891)
        self.assertEqual(w.viewport.molecule, w.session.molecule)
        self.assertIn("1.23456789 ", editor.toPlainText())

    def test_invalid_draft_survives_export_and_can_be_fixed_or_reverted(self):
        w, editor = self.window, self.editor
        source = editor.toPlainText()
        draft = source.replace("nprocs 16", "nprocs ???")
        editor.setPlainText(draft)
        editor.setFocus()
        w.viewport.setFocus()
        self.app.processEvents()
        self.assertEqual(editor.toPlainText(), draft)
        self.assertFalse(w.export_button.isEnabled())
        self.assertEqual(w.cores.value(), 16)
        with patch.object(w, "_error"), patch("orcaview.gui.main_window.QFileDialog.getSaveFileName") as dialog:
            w.export_input()
            self.assertFalse(w.save_project_dialog())
            dialog.assert_not_called()
        editor.setFocus()
        QTest.keyClick(editor, Qt.Key.Key_Escape)
        self.assertEqual(editor.toPlainText(), source)
        self.assertTrue(w.export_button.isEnabled())
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "test.inp")
            editor.setPlainText(source.replace("%maxcore 4096", "%MAXCORE 3200"))
            with patch("orcaview.gui.main_window.QFileDialog.getSaveFileName", return_value=(str(path), "")):
                w.export_input()
            self.assertEqual(path.read_text(), w.session.input_text())
            self.assertEqual(w.maxcore.value(), 3200)
