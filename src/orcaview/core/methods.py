"""ORCA 6.1.1 method presets shared by project validation, the GUI and input writers."""

from dataclasses import dataclass
from typing import Tuple

from ._advanced_methods import (
    ADVANCED_ALIASES, ADVANCED_GROUPS, check_extrapolation_basis, dispersion_options as dispersion_options,
)
from ._dft_methods import DFT_METHOD_ALIASES, DFT_METHOD_GROUPS, DLPNO_DFT_GROUP, DLPNO_DOUBLE_HYBRIDS, EXTRA_DFT_GROUPS
from ._state_catalog import (
    ACTIVE_SPACE_METHODS as ACTIVE_SPACE_METHODS,
    ELECTRON_CHANNEL_METHODS as ELECTRON_CHANNEL_METHODS,
    EXCITED_STATE_METHODS as EXCITED_STATE_METHODS,
    REFERENCE_FUNCTIONAL_METHODS as REFERENCE_FUNCTIONAL_METHODS,
    DOUBLE_HYBRID_RESPONSE, STATE_METHOD_ALIASES, STATE_METHOD_GROUPS,
)
from ._state_methods import RESPONSE_FUNCTIONALS as RESPONSE_FUNCTIONALS
from ._wavefunction_methods import (
    CANONICAL_MDCI, EXTRA_NDO_GROUPS, METHOD_ELEMENTS, METHOD_MAX_Z, OTHER_METHOD_GROUPS, RI_CANONICAL_CC,
)
from .elements import ATOMIC_NUMBERS


ORDINARY_JOBS = ("SP", "OPT", "FREQ", "OPT_FREQ")
MINIMUM_OPTIMIZATION_JOBS = ("OPT", "OPT_FREQ")
TS_OPTIMIZATION_JOBS = ("OPT_TS", "OPT_TS_FREQ")
OPTIMIZATION_JOBS = MINIMUM_OPTIMIZATION_JOBS + TS_OPTIMIZATION_JOBS
FREQUENCY_JOBS = ("FREQ", "OPT_FREQ", "OPT_TS_FREQ")
PATH_JOBS = TS_OPTIMIZATION_JOBS + ("IRC",)
ALL_JOBS = ORDINARY_JOBS + PATH_JOBS
# ORCA 6.1, Tables 4.1/4.2 (optimization) and §§3.9/3.10 (local correlation).
OPT_CONVERGENCE = ("LooseOpt", "NormalOpt", "TightOpt", "VeryTightOpt")
PNO_PRESETS = ("LoosePNO", "NormalPNO", "TightPNO")


def opt_convergence_options(job):
    if job in MINIMUM_OPTIMIZATION_JOBS:
        # In ORCA 6.1.1 an explicit Opt alongside TightOpt changes the default
        # SCF thresholds compared with TightOpt alone. Preserve both spellings.
        return ("Auto", *OPT_CONVERGENCE, *("Opt " + level for level in OPT_CONVERGENCE))
    if job in TS_OPTIMIZATION_JOBS:
        return ("Auto", *OPT_CONVERGENCE)
    return ("Auto",)


def inherited_opt_convergence(preset, job):
    choices = opt_convergence_options(job)
    if preset in choices:
        return preset
    level = (preset or "").removeprefix("Opt ")
    return level if level in choices else "Auto"


@dataclass(frozen=True)
class MethodPreset:
    name: str
    family: str
    basis_mode: str
    job_types: Tuple[str, ...]
    uses_numerical_frequencies: bool

    @property
    def uses_orbital_basis(self) -> bool:
        return self.basis_mode in ("orbital", "correlation")

    @property
    def allows_initial_gbw(self) -> bool:
        return self.basis_mode != "semiempirical"

    def validate_system(self, molecule, job="SP") -> None:
        check_extrapolation_basis(self.name, molecule)
        if self.name in RI_CANONICAL_CC and molecule.multiplicity != 1:
            raise ValueError(f"MDCI RI integrals in {self.name} require a closed-shell singlet reference")
        if self.name == "DLPNO-MP2" and job != "SP" and molecule.multiplicity != 1:
            raise ValueError("DLPNO-MP2 gradients require a restricted closed-shell singlet")
        upper_bound = METHOD_MAX_Z.get(self.name)
        elements = METHOD_ELEMENTS.get(self.name)
        for symbol in dict.fromkeys(atom.element for atom in molecule.atoms):
            if ((upper_bound is not None and ATOMIC_NUMBERS[symbol] > upper_bound)
                    or (elements is not None and symbol not in elements)):
                raise ValueError(f"The current basis or parameters for {self.name} do not cover {symbol}")

    def keywords(self, basis_keywords, job: str, method_keywords: str, *, numerical_frequency=False,
                 opt_convergence="Auto") -> str:
        words = [method_keywords] if method_keywords else []
        words.extend(basis_keywords)
        if job == "SP":
            words.append("SP")
        if job in TS_OPTIMIZATION_JOBS:
            words.append("OptTS")
            if opt_convergence != "Auto":
                words.append(opt_convergence)
        if job == "IRC":
            words.append("IRC")
        if job in MINIMUM_OPTIMIZATION_JOBS:
            words.append("Opt" if opt_convergence == "Auto" else opt_convergence)
        if job in FREQUENCY_JOBS:
            words.append("NumFreq" if self.uses_numerical_frequencies or numerical_frequency else "Freq")
        return " ".join(words)


# basis assignment, supported jobs and frequency differentiation
_PROFILES = {
    "standard": ("orbital", ALL_JOBS, False),
    "dft-d": ("orbital", ORDINARY_JOBS + TS_OPTIMIZATION_JOBS, False),
    "numeric-freq": ("orbital", ORDINARY_JOBS, True),
    "double-hybrid": ("correlation", ORDINARY_JOBS, True),
    "mp2-aux": ("correlation", ORDINARY_JOBS, True),
    "sp": ("orbital", ("SP",), False),
    "sp-aux": ("correlation", ("SP",), False),
    "fixed": ("fixed", ORDINARY_JOBS, False),
    "fixed-ts": ("fixed", ORDINARY_JOBS + TS_OPTIMIZATION_JOBS, False),
    "fixed-sp": ("fixed", ("SP",), False),
    "semiempirical": ("semiempirical", ORDINARY_JOBS, True),
    "semiempirical-sp": ("semiempirical", ("SP",), False),
}

METHODS = {}
METHOD_GROUPS = {}
# These labels expand to two ORCA keywords. Functionals with built-in dispersion
# (e.g. WB97X-D3BJ) retain the single keyword in the DFT tables.
DISPERSION_RECIPES = {
    "B3LYP-D3(BJ)": "B3LYP D3BJ", "PBE0-D3(BJ)": "PBE0 D3BJ",
    "PBE-D3(BJ)": "PBE D3BJ", "TPSS-D3(BJ)": "TPSS D3BJ",
    "B3LYP-D4": "B3LYP D4", "PBE0-D4": "PBE0 D4", "PBE-D4": "PBE D4",
    "r2SCAN-D4": "R2SCAN D4", "B2PLYP-D4": "B2PLYP D4",
}
_DISPERSION_GROUP = (("DFT dispersion correction combinations", tuple(
    (name, "double-hybrid" if name == "B2PLYP-D4" else "dft-d")
    for name in DISPERSION_RECIPES
)),)
_ALL_GROUPS = (DFT_METHOD_GROUPS + EXTRA_DFT_GROUPS + DLPNO_DFT_GROUP + _DISPERSION_GROUP
               + OTHER_METHOD_GROUPS + EXTRA_NDO_GROUPS + STATE_METHOD_GROUPS + ADVANCED_GROUPS)
for family, entries in _ALL_GROUPS:
    METHOD_GROUPS[family] = tuple(name for name, _ in entries)
    for name, profile in entries:
        METHODS[name] = MethodPreset(name, family, *_PROFILES[profile])

# Scientific names from the DFT tables (§3.3), in the ASCII spelling that can
# also be pasted into an ORCA input. Project identifiers predate these labels.
_FUNCTIONAL_CASE = (
    "mPWPW mPWLYP mPW1PW mPW1LYP mPW2PLYP mPW2-PLYP revPBE revPBE0 revPBE38 revTPSS revTM BHandHLYP TPSSh "
    "rSCAN r2SCAN r2SCANh r2SCAN0 r2SCAN38 r2SCAN50 r2SCAN-3c r2SCAN-D4 r2SCAN-CIDH r2SCAN-QIDH "
    "r2SCAN0-2 r2SCAN0-DH SOS1-r2SCAN-CIDH SOS1-r2SCAN-QIDH SOS1-r2SCAN0-2 SOS1-r2SCAN0-DH "
    "Pr2SCAN50 Pr2SCAN69 kPr2SCAN wPr2SCAN50 wr2SCAN "
    "revDSD-PBEP86/2021 revDOD-PBEP86/2021 revDSD-PBEP86-D4/2021 revDOD-PBEP86-D4/2021 "
    "wB97 wB97X wB97X-2 wB97X-3c wB97X-V wB97X-D3 wB97X-D3BJ wB97X-D4 wB97X-D4rev "
    "wB97M-V wB97M-D3BJ wB97M-D4 wB97M-D4rev wB2PLYP wB2GP-PLYP wB88PP86 wPBEPP86 "
    "SCS/SOS-wB2PLYP SCS-wB2GP-PLYP SOS-wB2GP-PLYP SCS-wB88PP86 SOS-wB88PP86 SCS-wPBEPP86 SOS-wPBEPP86"
).split()
_METHOD_CASE = {name.upper(): name for functional in _FUNCTIONAL_CASE
                for name in (functional, f"LibXC({functional})", f"DLPNO-{functional}")}
_METHOD_CASE["SF-TDA-BHANDHLYP"] = "SF-TDA-BHandHLYP"
for name, functional in DOUBLE_HYBRID_RESPONSE.items():
    _METHOD_CASE[name] = name.removesuffix(functional) + _METHOD_CASE.get(functional, functional)


def method_spelling(name: str) -> str:
    return _METHOD_CASE.get(name.upper(), name)


# Schema 1–3 readers know this subset of the catalog and the original three bases.
EARLIER_METHODS = frozenset(name for _, entries in DFT_METHOD_GROUPS + _DISPERSION_GROUP + OTHER_METHOD_GROUPS
                            for name, _ in entries) | {"CIS", "TD-DFT", "TDA-DFT", "CASSCF", "SC-NEVPT2"}

_CLI_NAMES = {name.casefold(): name for name in METHODS}
for aliases in (DFT_METHOD_ALIASES, STATE_METHOD_ALIASES, ADVANCED_ALIASES):
    _CLI_NAMES.update({alias.casefold(): keyword for alias, keyword in aliases.items()})
_CLI_NAMES["tddft"] = "TD-DFT"


def pno_options(name):
    if name in DLPNO_DOUBLE_HYBRIDS or ("DLPNO" in name and any(tag in name for tag in ("MP2", "CCSD"))):
        return ("Auto", *PNO_PRESETS)
    return ("Auto",)


def reference_options(name, job=None):
    if name == "DLPNO-MP2":
        return ("Auto", "RHF", "UHF") if job in (None, "SP") else ("Auto", "RHF")
    choices = _reference_methods(name)
    if job not in (None, "SP"):
        return tuple(choice for choice in choices if choice not in ("ROHF", "ROKS"))
    return choices


def _reference_methods(name):
    if name in DOUBLE_HYBRID_RESPONSE:
        return ("Auto", "RKS")
    if name == "HF":
        return ("Auto", "RHF", "UHF", "ROHF")
    if name in ("F12-DLPNO-MP2", "F12/D-DLPNO-MP2"):
        return ("Auto", "RHF")
    if name in RI_CANONICAL_CC:
        return ("Auto", "RHF")
    if "F12" in name or name in CANONICAL_MDCI or name in ("MP2", "RI-MP2"):
        return ("Auto", "RHF", "UHF")
    family = METHODS[name].family
    if name in DISPERSION_RECIPES:
        family = METHODS[DISPERSION_RECIPES[name].split()[0]].family
    if "double hybrid" in family.casefold().replace("-", " "):
        return ("Auto", "RKS", "UKS")
    if family.startswith(("Local density", "Generalized gradient", "Kinetic energy density", "LibXC")) or "hybrid" in family.casefold():
        return ("Auto", "RKS", "UKS", "ROKS")
    return ("Auto",)


def frozen_core_options(name):
    family = METHODS[name].family
    if (family in ("Perturbation theory", "Coupled cluster", "Configuration interaction and electron-pair methods", "Explicit correlation F12", "Automatic single-reference correlation (AUTOCI)")
            or "double hybrid" in family.casefold().replace("-", " ") or name == "B2PLYP-D4"):
        return ("Auto", "FrozenCore", "NoFrozenCore")
    return ("Auto",)


def canonical_method(name: str) -> str:
    try:
        return _CLI_NAMES[name.casefold()]
    except KeyError:
        raise ValueError(f"Unknown method {name!r}. Run orcaview methods to list available methods") from None
