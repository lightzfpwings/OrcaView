"""Map the molecular electrostatic potential directly on a density isosurface."""

from dataclasses import replace
import math

import numpy as np

from orcaview.core.units import BOHR_IN_ANGSTROM
from orcaview.results.electrostatic import ElectrostaticPotential
from orcaview.results.field_catalog import DEFAULT_DENSITY_LEVEL, DEFAULT_ESP_LIMIT
from orcaview.results.localization_fields import field_cube
from orcaview.results.orbital_surface import make_cube_surface


def prepare_esp_surface(wave, spacing=.2, padding=3., cancel=None):
    potential = ElectrostaticPotential(wave, cancel)
    return field_cube(wave, "density", spacing, padding, cancel), potential


def map_esp_surface(cube, potential, level=DEFAULT_DENSITY_LEVEL, color_limit=DEFAULT_ESP_LIMIT, cancel=None):
    if not math.isfinite(color_limit) or color_limit <= 0:
        raise ValueError("Choose a positive finite ESP color limit.")
    mesh = make_cube_surface(cube, 0, level, cancel)
    if not mesh.vertices:
        return mesh
    points = np.asarray(mesh.vertices) / BOHR_IN_ANGSTROM
    values = potential.values(points, cancel)
    return replace(mesh, potential=tuple(map(float, values)), color_limit=color_limit)
