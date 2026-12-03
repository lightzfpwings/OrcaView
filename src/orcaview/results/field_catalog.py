"""Names, atomic units and initial display levels for real-space scalar fields."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FieldSpec:
    label: str
    unit: str
    level: float


FIELD_SPECS = {
    "elf": FieldSpec("Electron localization function (ELF)", "dimensionless", .75),
    "lol": FieldSpec("Localized orbital locator (LOL)", "dimensionless", .5),
    "esp": FieldSpec("Electrostatic potential (ESP)", "Eh/e", .03),
    "density": FieldSpec("Electron density", "e/bohr³", .05),
    "charge-density": FieldSpec("Electronic charge density (−eρ)", "e/bohr³", .05),
    "spin-density": FieldSpec("Spin density (α − β)", "e/bohr³", .01),
    "alpha-density": FieldSpec("Alpha electron density", "e/bohr³", .025),
    "beta-density": FieldSpec("Beta electron density", "e/bohr³", .025),
    "density-gradient": FieldSpec("Electron density gradient magnitude", "e/bohr⁴", .05),
    "density-laplacian": FieldSpec("Electron density Laplacian", "e/bohr⁵", .1),
}

ESP_RED = (205, 47, 55)
ESP_BLUE = (48, 86, 183)
DEFAULT_ESP_LIMIT = .05
DEFAULT_DENSITY_LEVEL = .001


def potential_rgb(value, limit):
    """Diverging surface palette with a common zero and symmetric saturation."""
    end = ESP_RED if value < 0 else ESP_BLUE
    amount = min(abs(value) / limit, 1.)
    return tuple(round(255 + amount*(v - 255)) for v in end)


METHODS = {
    "mulliken": "Mulliken", "lowdin": "Löwdin", "scpa": "Ros–Schuit (SCPA)",
    "stout": "Stout–Politzer", "bickelhaupt": "Bickelhaupt", "nao": "Natural atomic orbitals (NAO)",
    "hirshfeld": "Hirshfeld", "becke": "Becke",
}
SPACE_METHODS = ("becke", "hirshfeld")
