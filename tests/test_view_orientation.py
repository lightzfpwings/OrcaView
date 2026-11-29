"""Geometric properties of the initial camera for asymmetric molecules."""

from itertools import combinations
import math
import unittest

from orcaview.core.models import Atom, Bond
from orcaview.gui.view_orientation import CARTESIAN_AXES, molecular_view


def project(frame, point):
    return tuple(sum(a*b for a, b in zip(row, point)) for row in frame)


class ViewOrientationTests(unittest.TestCase):
    def test_chiral_geometry_separates_eclipsed_atoms_under_rigid_motion_and_reordering(self):
        xyz = ((0., 0., 0.), (0., 0., 1.09), (1.275, 0., -.45),
               (-.839, 1.454, -.594), (-.910, -1.576, -.642))
        elements = ("C", "H", "F", "Cl", "Br")
        atoms = tuple(Atom(e, *p) for e, p in zip(elements, xyz))
        frame = molecular_view(atoms)
        visible = [project(frame, p) for p in xyz]
        self.assertGreater(min(math.dist(p[:2], q[:2]) for p, q in combinations(visible, 2)), .65)
        for a, b in combinations(range(len(xyz)), 2):
            self.assertAlmostEqual(math.dist(visible[a], visible[b]), math.dist(xyz[a], xyz[b]))
        x, y, z = frame
        volume = sum(z[i]*(x[(i+1)%3]*y[(i+2)%3] - x[(i+2)%3]*y[(i+1)%3]) for i in range(3))
        self.assertAlmostEqual(volume, 1.)

        def moved(p):
            x, y, z = p
            return (8+.6*y-.8*z, -2+.8*y+.6*z, 3+x)

        changed = tuple(Atom(e, *moved(p)) for e, p in zip(elements, xyz))
        rotated_frame = molecular_view(changed[::-1])
        for p, expected in zip(xyz, visible):
            relative = tuple(a-b for a, b in zip(moved(p), moved(xyz[0])))
            for actual, want in zip(project(rotated_frame, relative), expected):
                self.assertAlmostEqual(actual, want)

    def test_nearly_planar_and_degenerate_coordinates(self):
        planar = (Atom("C", 0, 0, 0), Atom("O", .01, 0, 1.18), Atom("F", 0, 1.12, -.68),
                  Atom("H", -.012, -.94, -.58))
        frame = molecular_view(planar)
        depths = [project(frame, (a.x, a.y, a.z))[2] for a in planar]
        self.assertLess(max(depths)-min(depths), .04)
        one = Atom("He", 3, -2, 1)
        for atoms in ((), (one,), (one, one, one)):
            self.assertEqual(molecular_view(atoms), CARTESIAN_AXES)

    def test_large_flat_scaffold_with_one_axial_ligand(self):
        atoms = [Atom("C", 1.4*x, 1.4*y, 0.) for x in range(-4, 5) for y in range(-4, 5)]
        atoms[1] = Atom("N", atoms[1].x, atoms[1].y, 0.)
        atoms[40] = Atom("Fe", 0., 0., 0.)
        atoms.append(Atom("O", 0., 0., 1.65))
        frame = molecular_view(tuple(atoms), (Bond(40, 81),))
        self.assertGreater(math.hypot(*project(frame, (0., 0., 1.65))[:2]), .65)
