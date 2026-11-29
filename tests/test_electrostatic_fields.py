"""Independent Coulomb, signed density, differential field and mapped surface checks."""

from concurrent.futures import CancelledError
from contextlib import redirect_stderr
from dataclasses import replace
import io
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest

from orcaview.application.structure_import import read_structure_file
from orcaview.core.units import BOHR_IN_ANGSTROM
from orcaview.io.cube_export import write_field_cube
from orcaview.io.esp_surface_export import write_esp_ply
from orcaview.results.field_catalog import ESP_BLUE, ESP_RED, potential_rgb
from orcaview.results.orbital_basis import GaussianShell, orbital_expansion, orbital_value

try:
    import numpy as np
    from orcaview.results.electrostatic import ElectrostaticPotential, _boys
    from orcaview.results.electrostatic_surface import map_esp_surface, prepare_esp_surface
    from orcaview.results.localization_fields import _basis_derivatives, field_cube, field_values
except ModuleNotFoundError as exc:
    if exc.name != "numpy":
        raise
    np = None

EXAMPLES = Path(__file__).resolve().parents[1] / "examples/orbitals"


@unittest.skipUnless(np is not None, "Requires NumPy")
class ElectrostaticFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oh, cls.ch2o, cls.uno, cls.unso = [read_structure_file(EXAMPLES / (name+".molden.input")).orbitals
                                               for name in ("OH", "formaldehyde", "OH.uno", "OH.unso")]

    def test_orca_vpot_across_nucleus_exterior_and_far_field(self):
        # Direct ORCA 6.1.1 orca_vpot results, the shipped RHF/SVP and UHF/def2-SVP jobs.
        pts = [[1.3, -.8, 2.1], [3., .5, -.7], [-1.5, 1.7, .3], [5, 5, 5],
               [.01, -.005, .002], [.53, -.45, .65], [-5, .2, .4], [10, -15, 12]]
        references = ((self.ch2o, [.033645468132, .559856258541, .878243995439, -.007917018898,
                                    513.7164375862229, 1.476811654959, .026056571107, -.001006409469]),
                      (self.oh, [.111293664905, -.012677990957, -.037767058132, .006033706818,
                                 682.1645065190352, 1.229673894258, -.001241378573, .000808757117]))
        for wave, expected in references:
            np.testing.assert_allclose(field_values(wave, pts, "esp"), expected, atol=2e-8, rtol=0)
        water = read_structure_file(EXAMPLES/"water.molden.input").orbitals
        water_reference = [.181978241382, .010844510884, .011752257738, .006229009569,
                           682.103960669651, 1.300310099640, .017066377790, .000886906346]
        np.testing.assert_allclose(field_values(water, pts, "esp"), water_reference, atol=2e-8, rtol=0)
        with self.assertRaisesRegex(ValueError, "point nucleus"):
            field_values(self.oh, [[0, 0, 0]], "esp")
        with self.assertRaisesRegex(ValueError, "effective nuclear"):
            field_values(replace(self.oh, core_electrons=None), pts, "esp")
        with self.assertRaisesRegex(ValueError, "spin difference"):
            field_values(self.unso, pts, "esp")

    def test_one_gaussian_potential_effective_charge_and_boys_limits(self):
        # One normalized s Gaussian electron around an effective +1 core.
        atom = self.oh.molecule.atoms[0]
        shell = GaussianShell.from_molden(atom, 0, [(1.7, 1.)], True, False)
        mol = replace(self.oh.molecule, atoms=(atom,))
        mo = replace(self.oh.orbitals[0], coefficients=[1.], occupation=1.)
        wave = replace(self.oh, shells=(shell,), molecule=mol, core_electrons=(7,), orbitals=(mo,))
        radii = np.array([.001, .05, .7, 2., 4., 20.])
        pts = np.column_stack([radii, radii*0, radii*0])
        ref = [math.erfc(math.sqrt(3.4)*r)/r for r in radii]
        np.testing.assert_allclose(field_values(wave, pts, "esp"), ref, atol=2e-12, rtol=1e-12)
        # Direct high-order Gauss-Legendre integration on the defining interval.
        u, w = np.polynomial.legendre.leggauss(160)
        u = (u+1)/2
        t = np.array([0., .06251, 1., 27.125, 63.99, 64.01, 150., 600.])
        values = _boys(10, t)
        for n in range(11):
            ref = np.exp(-t[:, None]*u*u) @ (.5*w*u**(2*n))
            np.testing.assert_allclose(values[n], ref, rtol=4e-12, atol=2e-16)

    def test_charge_spin_and_total_only_wavefunctions(self):
        pts = [[.4, .6, .8], [-.1, .4, 1.6]]
        for w in (self.oh, self.ch2o):
            rho, charge, alpha, beta, spin = [field_values(w, pts, key) for key in
                ("density", "charge-density", "alpha-density", "beta-density", "spin-density")]
            np.testing.assert_equal(charge, -rho)
            np.testing.assert_allclose(alpha+beta, rho, atol=1e-13)
            np.testing.assert_allclose(alpha-beta, spin, atol=1e-13)
        for field in ("charge-density", "esp", "density-gradient", "density-laplacian"):
            self.assertTrue(np.isfinite(field_values(self.uno, pts, field)).all())
        with self.assertRaisesRegex(ValueError, "Spin occupations"):
            field_values(self.uno, pts, "alpha-density")
        with self.assertRaisesRegex(ValueError, "spin difference"):
            field_values(self.unso, pts, "charge-density")

    def test_gradient_and_laplacian_against_scalar_finite_differences(self):
        h = .0003
        p = np.array([[.53,-.45,.65], [.4,.3,1.3], [-.25,.34,1.77]])
        for wave in (self.oh, self.ch2o):
            orbitals = [(m.occupation, orbital_expansion(wave.shells, m.coefficients))
                        for m in wave.orbitals if m.occupation]
            def density(point):
                return sum(f*orbital_value(exp, *point)**2 for f, exp in orbitals)
            grad, lap = [], []
            for point in p:
                g = []
                lap_here = 0.
                for step in np.eye(3)*h:
                    fm, fp = density(point-step), density(point+step)
                    g.append((fp-fm)/(2*h))
                    lap_here += (fp-2*density(point)+fm)/h**2
                grad.append(np.linalg.norm(g))
                lap.append(lap_here)
            np.testing.assert_allclose(field_values(wave, p, "density-gradient"), grad, rtol=2e-6, atol=2e-7)
            np.testing.assert_allclose(field_values(wave, p, "density-laplacian"), lap, rtol=3e-6, atol=2e-6)
        # Cartesian d/g contain non-harmonic polynomials, spherical h does not.
        for l, spherical in ((2,False), (4,False), (5,True)):
            shell = GaussianShell.from_molden(self.oh.molecule.atoms[0], l, [(1.1,.7),(.42,.3)], spherical, False)
            v, _, lap = _basis_derivatives((shell,), p, True, True, None)
            for i, c in enumerate(np.eye(v.shape[1])):
                exp = orbital_expansion((shell,), c)
                expected = [sum((orbital_value(exp, *(pt+d))-2*orbital_value(exp, *pt)+orbital_value(exp, *(pt-d)))/h**2
                                for d in np.eye(3)*h) for pt in p]
                np.testing.assert_allclose(lap[:, i], expected, atol=1e-6, rtol=1e-6)

    def test_cube_axis_shift_units_and_complete_surface_export(self):
        # Atoms align with grid points on the unshifted lattice at these settings.
        cube = field_cube(self.oh, "esp", .5, 1.)
        self.assertTrue(np.isfinite(cube.fields[0].values).all())
        self.assertEqual(cube.comments[1], "Eh/e")
        self.assertLess(cube.grid.origin[0], -1.)
        xyz = np.asarray([cube.grid.point(*i) for i in np.ndindex(cube.grid.shape)]) / BOHR_IN_ANGSTROM
        np.testing.assert_allclose(field_values(self.oh, xyz, "esp"), cube.fields[0].values, atol=1e-12)
        density, evaluator = prepare_esp_surface(self.ch2o, .35, 3.)
        surface = map_esp_surface(density, evaluator)
        self.assertFalse(surface.clipped)
        self.assertLess(min(surface.potential), -.04)
        self.assertGreater(max(surface.potential), .03)
        pts = np.array(surface.vertices[::101])/BOHR_IN_ANGSTROM
        np.testing.assert_allclose(surface.potential[::101], field_values(self.ch2o, pts, "esp"), atol=2e-12)
        with TemporaryDirectory() as temp:
            ply, target = Path(temp)/"map.ply", Path(temp)/"field.cube"
            write_esp_ply(ply, surface, .001)
            header, data = ply.read_text().split("end_header\n")
            self.assertIn(f"element vertex {len(surface.vertices)}", header)
            self.assertIn(f"element face {len(surface.faces)}", header)
            rows = data.splitlines()
            for i in range(0, len(surface.vertices), 117):
                x,y,z,v,*rgb = rows[i].split()
                np.testing.assert_allclose([*map(float,(x,y,z,v))], [*surface.vertices[i],surface.potential[i]],atol=1e-10)
                self.assertEqual(tuple(map(int, rgb)),potential_rgb(surface.potential[i], .05))
            self.assertEqual(len(rows), len(surface.vertices)+len(surface.faces))
            write_field_cube(target, cube)
            reopened = read_structure_file(target).cube_grid
            self.assertEqual(reopened.comments[1], "Eh/e")
            np.testing.assert_allclose(reopened.fields[0].values, cube.fields[0].values, rtol=6e-9)
            old = ply.read_bytes()
            cancelled = Event()
            cancelled.set()
            with self.assertRaises(CancelledError):
                write_esp_ply(ply,surface,.001,cancelled)
            self.assertEqual(old,ply.read_bytes())
            with self.assertRaisesRegex(ValueError,"no ESP"):
                write_esp_ply(ply,map_esp_surface(density,evaluator,level=1e3),1e3)
            self.assertEqual(old,ply.read_bytes())
            with self.assertRaises(CancelledError):
                ElectrostaticPotential(self.ch2o, cancelled)
        with self.assertRaisesRegex(ValueError, "color limit"):
            map_esp_surface(density, evaluator, color_limit=float("nan"))
        self.assertEqual([potential_rgb(v,.05) for v in (-1,0,1)], [ESP_RED,(255,255,255),ESP_BLUE])

    def test_cli_map_and_charge_density_and_input_protection(self):
        from orcaview.cli import main
        with TemporaryDirectory() as temp:
            src = Path(temp)/"input.molden.input"
            src.write_bytes((EXAMPLES/"OH.molden.input").read_bytes())
            original = src.read_bytes()
            ply, cube = Path(temp)/"map.ply", Path(temp)/"charge.cube"
            args = ["wavefunction", "surface-esp", str(src), "--spacing", ".5", "--color-limit",".03","-o"]
            self.assertEqual(main([*args,str(ply)]),0)
            self.assertIn("symmetric_esp_color_limit_Eh_per_e 0.03",ply.read_text())
            with redirect_stderr(io.StringIO()):
                self.assertNotEqual(main([*args,str(src)]),0)
            self.assertEqual(src.read_bytes(),original)
            self.assertEqual(main(["wavefunction","field","charge-density",str(src),"--spacing",".5","-o",str(cube)]),0)
            self.assertLess(read_structure_file(cube).cube_grid.fields[0].minimum,0.)
