"""Independent point, population, metric and reference checks on the embedded kernels."""

import csv
from dataclasses import replace
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from concurrent.futures import CancelledError

from orcaview.application.structure_import import read_structure_file
from orcaview.core.units import BOHR_IN_ANGSTROM
from orcaview.io.cube_export import write_field_cube
from orcaview.results.orbital_basis import angular_functions, orbital_expansion, orbital_value

try:
    import numpy as np
    from orcaview.results.localization_fields import basis_values, field_cube, field_values
    from orcaview.results.natural_bonds import natural_bonds
    from orcaview.results.orbital_analysis import OrbitalAnalysis
    from orcaview.results.wavefunction_density import atomic_populations
except ModuleNotFoundError as exc:
    if exc.name != "numpy":
        raise
    np = None


EXAMPLES = Path(__file__).resolve().parents[1] / "examples/orbitals"


@unittest.skipUnless(np is not None, "Requires NumPy")
class WavefunctionAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oh, cls.ch2o, cls.uno, cls.unso = [read_structure_file(EXAMPLES / name).orbitals for name in
            ("OH.molden.input", "formaldehyde.molden.input", "OH.uno.molden.input", "OH.unso.molden.input")]

    def test_orca_611_oh_spin_and_charge(self):
        # Independent UHF/def2-SVP ORCA 6.1.1, same input geometry as the wavefunction.
        for method, charge, spin in (("mulliken", -.201115, 1.050403), ("lowdin", -.072938, 1.010459)):
            o, h = atomic_populations(self.oh, method)
            np.testing.assert_allclose((o.charge, h.charge, o.spin, h.spin),
                                       (charge, -charge, spin, 1.-spin), atol=5.1e-7, rtol=0)
            np.testing.assert_allclose((o.alpha+h.alpha, o.beta+h.beta), (5, 4), atol=1e-8)
            signed = atomic_populations(self.unso, method)
            self.assertIsNone(signed[0].charge)
            np.testing.assert_allclose([r.spin for r in signed], [o.spin, h.spin], atol=3e-7)
        self.assertIsNone(atomic_populations(replace(self.oh, core_electrons=None))[0].charge)
        original = atomic_populations(self.oh)[0]
        self.assertAlmostEqual(atomic_populations(replace(self.oh, core_electrons=(2, 0)))[0].charge, original.charge-2)
        self.assertTrue(all(r.spin is None for r in atomic_populations(self.uno, "npa")))

    def test_analytic_gradients_include_spherical_and_cartesian_high_l(self):
        point = np.array([[.38, -.41, .95], [-.13, .37, .54]])
        for ell, spherical in ((0, True), (1, False), (2, True), (3, False), (4, False), (5, True)):
            shell = replace(self.oh.shells[0], functions=angular_functions(ell, spherical, True))
            vals, grad = basis_values([shell], point, True)
            for i, c in enumerate(np.eye(len(shell.functions))):
                expansion = orbital_expansion([shell], c)
                def values(coords):
                    return np.array([orbital_value(expansion, *p) for p in coords])
                np.testing.assert_allclose(vals[:, i], values(point), atol=1e-12)
                for axis, step in enumerate(np.eye(3)*1e-5):
                    diff = (values(point+step) - values(point-step)) / 2e-5
                    np.testing.assert_allclose(grad[axis, :, i], diff, atol=1e-8)

    def test_fields_against_independent_mo_finite_differences(self):
        pts = np.array([[.31, -.74, .26], [.2, .15, 1.3], [-.3, .4, 1.8]])
        for w in (self.oh, self.ch2o):
            rho, tau, weiz = [], [], []
            explicit = any(m.spin == "Beta" for m in w.orbitals)
            for spin in ("Alpha", "Beta"):
                r, t, dr = np.zeros(len(pts)), np.zeros(len(pts)), np.zeros_like(pts)
                for mo in w.orbitals:
                    if not mo.occupation or explicit and mo.spin != spin:
                        continue
                    f = mo.occupation if explicit else mo.occupation/2
                    exp = orbital_expansion(w.shells, mo.coefficients)
                    for i, point in enumerate(pts):
                        v = orbital_value(exp, *point)
                        g = np.array([(orbital_value(exp, *(point+d))-orbital_value(exp, *(point-d)))/2e-5
                                      for d in 1e-5*np.eye(3)])
                        r[i] += f*v*v
                        t[i] += .5*f*(g @ g)
                        dr[i] += 2*f*v*g
                rho.append(r)
                tau.append(t)
                weiz.append((dr**2).sum(axis=1)/(8*r))
            d0 = .3*(6*np.pi**2)**(2/3)*sum(x**(5/3) for x in rho)
            density, kinetic = sum(rho), sum(tau)
            expected = (density, rho[0]-rho[1], 1/(1+((kinetic-sum(weiz))/d0)**2), d0/(d0+kinetic))
            for key, ref in zip(("density", "spin-density", "elf", "lol"), expected):
                np.testing.assert_allclose(field_values(w, pts, key), ref, atol=3e-8)
        for key in ("lol", "elf"):
            np.testing.assert_equal(field_values(self.oh, [[120, 0, 0]], key), [0.])
            with self.assertRaisesRegex(ValueError, "Spin occupations"):
                field_values(self.uno, pts, key)
        # Independent ORCA 6.1.1 occupied-MO Cube values, fourth-order central
        # differences on a 0.04-bohr grid centered on this point.
        for wave, reference in ((self.oh, (.84455221, .56882163)), (self.ch2o, (.43749110, .42349971))):
            actual = [field_values(wave, [[.53, -.45, .65]], key).item() for key in ("elf", "lol")]
            np.testing.assert_allclose(actual, reference, rtol=0, atol=6e-6)
        np.testing.assert_allclose(field_values(self.oh, pts, "spin-density"),
                                   field_values(self.unso, pts, "spin-density"), atol=3e-7)
        with self.assertRaisesRegex(ValueError, "only the spin"):
            field_values(self.unso, pts, "density")
        with self.assertRaisesRegex(ValueError, "complete"):
            field_values(replace(self.oh, orbitals=self.oh.orbitals[:2]), pts, "density")

    def test_single_orbital_elf_and_spin_empty_channel(self):
        shell = self.oh.shells[0]
        mo = replace(self.oh.orbitals[0], coefficients=[1.], occupation=1.)
        w = replace(self.oh, shells=(shell,), orbitals=(mo,))
        pts = [[.2, .25, .3], [.6, .1, -.1]]
        np.testing.assert_equal(field_values(w, pts, "elf"), [1, 1])
        np.testing.assert_equal(field_values(w, pts, "density"), field_values(w, pts, "spin-density"))

    def test_cube_round_trip_order_and_cancel(self):
        cube = field_cube(self.oh, "spin-density", spacing=.37, padding=1.1)
        with TemporaryDirectory() as temp:
            target = Path(temp) / "spin.cube"
            write_field_cube(target, cube)
            copy = read_structure_file(target).cube_grid
            np.testing.assert_allclose(copy.grid.steps, cube.grid.steps, atol=1e-10)
            np.testing.assert_allclose(copy.grid.origin, cube.grid.origin, atol=1e-10)
            for idx in ((0, 0, 0), (2, 3, 4), tuple(n-1 for n in cube.grid.shape)):
                i = np.ravel_multi_index(idx, copy.grid.shape)
                point = np.array(copy.grid.point(*idx))/BOHR_IN_ANGSTROM
                expected = field_values(self.oh, [point], "spin-density")[0]
                self.assertAlmostEqual(copy.fields[0].values[i], expected, places=8)
            cancel = Event()
            cancel.set()
            target.write_text("previous")
            with self.assertRaises(CancelledError):
                write_field_cube(target, cube, cancel=cancel)
            self.assertEqual(target.read_text(), "previous")
            with self.assertRaises(CancelledError):
                field_cube(self.oh, "elf", cancel=cancel)
            with self.assertRaisesRegex(ValueError, "million points"):
                field_cube(self.oh, "elf", spacing=.001)

    def test_formaldehyde_against_published_orca_nbo7_and_metric(self):
        # ORCA 6.1 manual §5.2, RHF/SVP. The search and atomic orthogonalization are independent.
        w = self.ch2o
        r = natural_bonds(w)
        self.assertTrue(r.has_fock)
        self.assertEqual([o.atoms for o in r.orbitals if o.kind == "LP"], [(2,), (2,)])
        self.assertEqual(sorted(o.atoms for o in r.orbitals if o.kind == "BD"), [(1, 2), (1, 2), (1, 3), (1, 4)])
        self.assertEqual(sum(o.kind == "CR" for o in r.orbitals), 2)
        self.assertAlmostEqual(r.total_electrons, 16, places=6)
        self.assertAlmostEqual(r.lewis_electrons, 15.89671, delta=2e-5)
        lone_pairs = sorted(o.occupancy for o in r.orbitals if o.kind == "LP")
        np.testing.assert_allclose(lone_pairs, [1.91757, 1.98853], atol=2e-5, rtol=0)
        charge = [a.charge for a in atomic_populations(w, "npa")]
        np.testing.assert_allclose(charge, [.37265, -.59134, .10934, .10934], atol=.0002, rtol=0)
        c = np.array([mo.coefficients for mo in r.wave.orbitals])
        a = OrbitalAnalysis(w)
        s = a.overlap()
        np.testing.assert_allclose(c @ s @ c.T, np.eye(len(c)), atol=2e-7)
        np.testing.assert_allclose(np.diag(c @ s @ a.density @ s @ c.T), [o.occupancy for o in r.orbitals], atol=1e-8)
        self.assertGreater(len(r.interactions), 0)
        for interaction in r.interactions[:2]:
            self.assertEqual(r.orbitals[interaction.donor-1].kind, "LP")
            self.assertEqual(r.orbitals[interaction.acceptor-1].kind, "BD*")
            self.assertAlmostEqual(interaction.energy_kcal_mol, 26.11, delta=.006)
        canon = np.array([mo.coefficients for mo in w.orbitals])
        fock = (s @ canon.T * [mo.energy for mo in w.orbitals]) @ canon @ s
        for interaction in r.interactions:
            d, v = interaction.donor-1, interaction.acceptor-1
            gap = c[v] @ fock @ c[v] - c[d] @ fock @ c[d]
            reference = 2*(c[d] @ fock @ c[v])**2/gap*627.509474
            self.assertAlmostEqual(interaction.energy_kcal_mol, reference, places=7)

    def test_open_shell_nbo_and_no_canonical_fock(self):
        r = natural_bonds(self.oh)
        for spin, expected in (("Alpha", 5), ("Beta", 4)):
            self.assertAlmostEqual(sum(o.occupancy for o in r.orbitals if o.channel == spin), expected, places=7)
        for i in r.interactions:
            self.assertEqual(r.orbitals[i.donor-1].channel, r.orbitals[i.acceptor-1].channel)
        r = natural_bonds(replace(self.ch2o, kind="natural"))
        self.assertFalse(r.has_fock)
        self.assertFalse(r.interactions)
        with self.assertRaises(ValueError):
            natural_bonds(self.oh, threshold=float("nan"))

    def test_cli_file_guards_and_reopened_project(self):
        from orcaview.application.project import save_project
        from orcaview.cli import main
        from orcaview.cli_io import load_session
        from contextlib import redirect_stderr
        with TemporaryDirectory() as temp:
            source = Path(temp) / "sample.molden.input"
            source.write_bytes((EXAMPLES / "OH.molden.input").read_bytes())
            project, table = Path(temp) / "saved.json", Path(temp) / "atoms.csv"
            save_project(load_session(source), project)
            cmd = ["wavefunction", "populations", str(project), "--method", "npa", "--format", "csv", "-o"]
            self.assertEqual(main([*cmd, str(table)]), 0)
            self.assertEqual(len(list(csv.DictReader(io.StringIO(table.read_text())))), 2)
            before = source.read_bytes(), project.read_bytes()
            with redirect_stderr(io.StringIO()):
                for original in (source, project):
                    self.assertNotEqual(main([*cmd, str(original)]), 0)
            self.assertEqual(before, (source.read_bytes(), project.read_bytes()))
            moved = Path(temp) / "moved.json"
            moved.write_text(project.read_text().replace(json.dumps(str(source)),
                                                         json.dumps(r"C:\work\sample.molden.input")))
            self.assertEqual(main(["wavefunction", "populations", str(moved), "-o", str(table)]), 0)
            with redirect_stderr(io.StringIO()):
                self.assertNotEqual(main(["wavefunction", "populations", str(moved), "-o", str(source)]), 0)
            self.assertEqual(before[0], source.read_bytes())
            self.assertEqual(main(["wavefunction", "nbo", str(source), "-o", str(table)]), 0)
            self.assertAlmostEqual(json.loads(table.read_text())["total_electrons"], 9.)
