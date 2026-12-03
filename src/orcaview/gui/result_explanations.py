"""Localized explanations keyed by the result's original scientific quantity."""

from orcaview.i18n import tr


_SINGLE_POINT_ENERGY = (
    "Total energy reported for this geometry at the chosen level of theory. "
    "Compare energies only with compatible methods, basis sets, and corrections."
)
_PROPERTIES = {
    "Final single-point energy": _SINGLE_POINT_ENERGY,
    "Total SCF energy": (
        "Energy at the self-consistent field stage. Post-SCF correlation and other corrections can change the final reported energy."
    ),
    "Total coupled-cluster energy": (
        "Total electronic energy at the reported coupled-cluster level. It combines the reference energy and its correlation correction."
    ),
    "Coupled-cluster correlation energy": (
        "Energy correction from correlated electron motion in the coupled-cluster model. It is added to the reference energy."
    ),
    "T1 diagnostic": (
        "Dimensionless measure based on coupled-cluster single-excitation amplitudes. "
        "An elevated value can flag that a single electronic reference may be inadequate."
    ),
    "Dispersion model": (
        "Energy correction for dispersion, which arises from correlated fluctuations of the electron density. "
        "This interaction can be important in weakly bound structures."
    ),
    "CPCM dielectric energy": (
        "Electrostatic solvation contribution from polarization of the continuum solvent by the solute."
    ),
    "SMD nonelectrostatic CDS term": (
        "SMD solvation contribution for cavity formation, dispersion, and solvent structure. "
        "It complements the electrostatic part of the model."
    ),
    "⟨S²⟩": (
        "Expectation value of the squared total spin. A pure spin state has ⟨S²⟩ = S(S + 1) in units of ℏ². "
        "A deviation can indicate spin contamination."
    ),
    "HOMO": (
        "Energy of the highest occupied molecular orbital in the reported spin channel. "
        "The orbital can indicate where the molecule donates electron density."
    ),
    "LUMO": (
        "Energy of the lowest unoccupied molecular orbital in the reported spin channel. "
        "The orbital can indicate where the molecule accepts electron density."
    ),
    "HOMO–LUMO gap": (
        "Difference between the lowest unoccupied and highest occupied orbital energies within the same spin channel. "
        "It depends on the method. Optical transition energies come from excited-state calculations."
    ),
    "Gibbs free energy G": (
        "G = H − TS combines enthalpy and entropy at the reported temperature and pressure. "
        "Differences can be used to compare thermodynamic favorability under consistent conditions and standard states."
    ),
    "Enthalpy H": (
        "H = U + pV includes the pressure–volume contribution to internal energy. "
        "Enthalpy differences correspond to heat exchange at constant pressure when only pressure–volume work is involved."
    ),
    "Internal energy U": (
        "Sum of electronic energy, zero-point vibrational energy, and thermal contributions from molecular motion at the reported temperature."
    ),
    "Zero-point vibrational energy ZPE": (
        "Vibrational energy that remains at absolute zero. In the harmonic approximation, each vibrational mode contributes half a vibrational quantum."
    ),
    "Entropy term T·S": (
        "Entropy multiplied by the absolute temperature. It has units of energy and enters Gibbs free energy as −TS."
    ),
    "Gibbs energy correction G−E(el)": (
        "Difference between Gibbs free energy and the electronic reference energy. "
        "It includes zero-point and thermal effects, including the entropy contribution."
    ),
    "Dipole magnitude": (
        "Length of the dipole moment vector, a measure of overall charge separation. "
        "For a charged molecule, the value depends on the coordinate origin."
    ),
    "Isotropic static polarizability": (
        "Average of the three diagonal components of the static polarizability tensor. "
        "It describes how readily a molecule develops an induced dipole in a static electric field, averaged over directions."
    ),
    **dict.fromkeys(
        (f"{method} correlation energy" for method in ("MP2", "RI-MP2", "DLPNO-MP2", "SCS-MP2")),
        "Second-order perturbation correction for correlated electron motion relative to the reference state. "
        "The reported MP2 variant determines how this correction is evaluated.",
    ),
    **dict.fromkeys((f"Dipole moment {axis}" for axis in "XYZ"), (
        "Signed component of the dipole moment along the selected Cartesian axis. "
        "The component depends on the molecular orientation and, for a charged molecule, the origin."
    )),
    **dict.fromkeys((f"Static polarizability α{a}{b}" for a in "XYZ" for b in "XYZ"), (
        "Relates an applied static electric field along the second axis to the induced dipole along the first axis. "
        "The axes refer to the printed Cartesian coordinates."
    )),
    **dict.fromkeys((f"Rotational constant {axis}" for axis in "ABC"), (
        "Rotational constant for a principal axis of inertia. For an axis with a nonzero moment of inertia, "
        "the constant is inversely proportional to that moment and affects rotational level spacing."
    )),
}

_POPULATION_QUANTITIES = {
    "electrons": "Number of electrons assigned to each atom by the population model. Fractional values describe how the model partitions electron density.",
    "charge": "Partial charge assigned to each atom. Positive values indicate electron depletion and negative values indicate electron enrichment in the model.",
    "spin": "Difference between the α and β electron populations assigned to each atom. Its sign identifies the locally dominant spin population.",
}
_POPULATION_METHODS = {
    "mulliken": "Mulliken analysis partitions overlap populations between the contributing atoms and can be sensitive to the basis set.",
    "loewdin": "Löwdin analysis partitions the population after symmetrically orthogonalizing the atomic basis functions.",
    "hirshfeld": "Hirshfeld analysis partitions the electron density using contributions from reference atoms as weights.",
    "mbis": "MBIS partitions the electron density by fitting a minimal set of atom-centered model densities.",
}

_SPECTRA = {
    "vibrations": (
        "Normal-mode wavenumbers describe collective atomic motions around the reported geometry. "
        "A significant imaginary mode, shown as a negative wavenumber, indicates negative curvature along that motion."
    ),
    "ir": (
        "Infrared absorption is driven by changes in the dipole moment during a vibration. "
        "The wavenumber locates a band and the intensity describes its absorption strength."
    ),
    "raman": (
        "Raman scattering is driven by changes in polarizability during a vibration. "
        "Activity reflects the scattering response and the depolarization ratio compares the perpendicular and parallel polarization components."
    ),
    "uvvis": (
        "Transitions between electronic states give absorption energies or wavelengths. "
        "The dimensionless oscillator strength describes how strongly each transition absorbs light."
    ),
    "cd": (
        "Electronic circular dichroism measures the difference in absorption of left- and right-circularly polarized light. "
        "The signed rotatory strength determines the sign and relative strength of each transition's contribution."
    ),
}
_NMR = {
    "NMR chemical shielding": (
        "The electrons modify the magnetic field experienced by each nucleus. "
        "The isotropic shielding is the average over directions. Chemical shifts are obtained relative to a reference."
    ),
    "NMR spin–spin coupling": (
        "The isotropic J coupling in hertz measures the indirect magnetic interaction between a pair of nuclei. "
        "It can cause splitting of NMR resonances."
    ),
}


def property_explanation(prop) -> str:
    """Explain a scalar as identified by its canonical ORCA property label."""
    return tr(_PROPERTIES.get(prop.label, ""))


def dataset_explanation(data) -> str:
    """Explain a dataset using its scientific quantity and, when known, method."""
    if data.kind == "energy":
        if "orca-final-single-point-energy" in data.quality:
            return tr(_SINGLE_POINT_ENERGY)
        return tr("Energy associated with the selected structure. Its interpretation depends on the calculation that produced it.")
    if data.kind == "atomic_charge":
        return tr(_POPULATION_QUANTITIES["charge"])
    if data.kind == "chelpg-charge":
        return tr("CHELPG atomic charges are fitted to reproduce the molecular electrostatic potential at grid points around the molecule.")
    method, _, quantity = data.kind.partition("-")
    population = _POPULATION_QUANTITIES.get(quantity)
    scheme = _POPULATION_METHODS.get(method)
    if population and scheme:
        return f"{tr(population)} {tr(scheme)}"
    return ""


def spectrum_explanation(spectrum) -> str:
    """Explain a spectrum, distinguishing shielding and coupling in NMR."""
    explanations, key = (_NMR, spectrum.title) if spectrum.kind == "nmr" else (_SPECTRA, spectrum.kind)
    return tr(explanations.get(key, ""))
