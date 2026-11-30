# Orbital sets and composition

Open an ORCA orbital file, then choose **Convert and open**. OrcaView reads real, spherical-basis ORCA 6.1.1 files with its built-in converter. Each set gets its own Molden file, e.g. `job.molden.input`, `job.uno.molden.input` and `job.unso.molden.input`. An existing file can be reopened or explicitly replaced. The converted file records the orbital type and can be moved or renamed. For a different ORCA binary layout, **Browse…** selects a matching official converter. [ORCA wavefunction types](https://www.faccts.de/docs/orca/6.1/manual/contents/modelchemistries/hftype.html) · [ORCA converters](https://www.faccts.de/docs/orca/6.1/manual/contents/utilitiesvisualization/utilities.html)

| Source | Orbitals and occupations shown |
| --- | --- |
| `.gbw` | File orbitals with energies, occupations and separate spin channels when present. A complete orbital set also offers natural orbitals of the total density. |
| `.uno` | ORCA's unrestricted natural orbitals with their fractional occupations. |
| `.unso` | Natural orbitals of the spin density. Occupations retain their sign and sum to the spin-density trace. |
| `.uco` | Natural orbitals of the spin-summed density by default. The orbital-set menu also exposes the original alpha and beta corresponding orbitals. |
| `.qro` | Natural orbitals of the density encoded in the QRO file. Use the orbital-set menu for the original QROs and their quasi-restricted energies. Open the companion UNO to recover the original unrestricted fractional occupations. |
| `.loc`, `.loc.gbw` | Natural orbitals of the supplied density, with the localized orbital set available in the same menu. |
| `.nat`, `.mp2nat`, `.mdcinat` | The natural orbitals and occupation eigenvalues saved by the electronic-structure calculation. |

Select an orbital to draw both phases of its wavefunction. The orbital and atom indices in this panel start at zero, following ORCA. The sign of an isosurface represents orbital phase. The sign of an UNSO occupation is a separate property of the spin density. An UNSO file alone supplies no total electronic charge. Check the charge and multiplicity before reusing that geometry for an ORCA input. Within a subspace of equal occupation, several choices of natural orbitals give the same density.

## Viewing an isosurface

**Standard** is the default surface quality. For Molden files, when the molecular grid is too coarse near a nucleus, OrcaView evaluates the Gaussian basis on finer local grids around enclosed lobes. Cube files use their supplied samples and monotone interpolation. Changing quality or phase colors changes the display. Occupations and decomposition percentages come from the selected orbital.

The atom spheres and bonds obscure the parts of an isosurface behind them. Rotating the model or changing atom size can reveal a lobe. A discrete GPU is preferred when available. The CPU renderer and the vector PDF export use the same molecular depth geometry.

**Fast interaction** is on by default when the view uses a GPU. Dragging or scrolling draws the surface layer at 75% of its usual width and height, then scales it to the window. Releasing a drag or pausing after scrolling restores full resolution. The workspace and wavefunction analysis use the same preference. Image exports draw the selected surface at the requested output size.

## Orbital decomposition

Expand **Orbital decomposition** at the bottom left, below the orbital list. Choose a method and grouping there. The **Orbital contributions** table opens to the right of the isosurface. Drag the divider to adjust its width or close **Orbital decomposition** to give the surface the full viewing area. Selecting another orbital updates both the table and the surface. Each percentage is the share of the selected orbital under the chosen method, independent of the isovalue used to draw the surface.

| Methods | Definition and grouping |
| --- | --- |
| Mulliken | Splits overlap terms equally between the two basis functions. Group by atom, by angular momentum (s, p, d, f, g, h), or by both. |
| Löwdin | Squared projections onto symmetrically orthogonalized basis functions. Offers the same three groupings. |
| Ros–Schuit (SCPA) | Squared AO coefficients normalized to their sum. Offers all three groupings. |
| Stout–Politzer, Bickelhaupt | Split overlap terms using local squared coefficients of the selected orbital or occupation-weighted coefficients across the electron-density set, respectively. Both offer all three groupings. |
| Natural atomic orbitals (NAO) | Projects onto orthonormal atomic orbitals obtained from the total density, including core, valence and Rydberg functions. Requires known effective charges and spherical d and higher shells. Offers all three groupings. |
| Hirshfeld | Integrates the squared orbital amplitude using stockholder weights from spherical neutral-atom reference densities (H through Lr). Reports atomic shares. |
| Becke | Integrates the squared orbital amplitude over size-adjusted, overlapping atomic regions. Reports atomic shares. |

Overlap-based analyses can report signed atomic or shell contributions. Bickelhaupt and NAO require the complete electron-density set. Wavefunction-based real-space integrals are checked against the analytic orbital norm and successive grid refinements. Each method runs offline. [Population and orbital-composition definitions, Multiwfn manual §§3.9–3.10](https://web.mit.edu/multiwfn_v3.4/Manual_3.4.pdf) · [NAO construction in PySCF](https://pyscf.org/_modules/pyscf/lo/nao.html) · [Hirshfeld reference data](https://doi.org/10.5281/zenodo.21291022)

For an orbital-amplitude **Cube**, select a dataset and confirm **This Cube field is an orbital amplitude**. Becke and Hirshfeld report atomic shares of the squared amplitude within that grid. Cube coordinates and field values alone supply neither AO coefficients nor occupation numbers.

## Wavefunction analysis

Open a Molden wavefunction or a supported ORCA orbital binary. In **Orbitals → Wavefunction analysis…**, choose a tab and click **Calculate**. Reopening a project uses its verified original orbital file. The desktop package includes the calculation kernels. The command-line installation needs NumPy.

| Tab | Controls and results |
| --- | --- |
| Real-space fields | Choose a scalar field or map ESP onto an electron density isosurface. Set the grid spacing and margin in Å. Scalar fields export as Gaussian Cube files. The mapped surface exports as a colored PLY mesh. |
| Charges and spin | Choose Mulliken, Löwdin or natural population analysis (NPA). The table gives the net atomic charge, electron count, α and β populations and their difference. Export writes a CSV in the input atom order. |
| Natural bond orbitals | Run the built-in one- and two-center search. Selecting an orbital displays its signed surface. The table reports core orbitals (CR), lone pairs (LP), bonds (BD), antibonds (BD*), their occupancies and bond polarizations. **All orbitals** includes the remaining one-center complement. **Donor–acceptor E(2)** lists interactions by stabilization energy. Export writes the tables and settings as JSON. |

### Fields and spin

OrcaView analytically differentiates the contracted Gaussian basis functions and sums the occupied real molecular orbitals in each spin channel. Electron and spin densities are in e/bohr³. For each spin, the kinetic-energy density is τσ = ½ Σᵢ fᵢσ |∇ψᵢσ|². With D = Σσ [τσ − |∇ρσ|²/(8ρσ)] and D₀ = (3/10)(6π²)^(2/3) Σσ ρσ^(5/3), ELF = 1/[1 + (D/D₀)²] and LOL = D₀/(D₀ + Σσ τσ). Both are dimensionless. The two localization fields are set to zero below a total density of 10⁻¹⁰ e/bohr³ to define the vacuum limit. [Spin-polarized ELF](https://www.whxb.pku.edu.cn/EN/abstract/article/1000-6818/27788) · [ELF and LOL definitions, Multiwfn manual](https://web.mit.edu/multiwfn_v3.4/Manual_3.4.pdf)

The canonical closed-shell and spin-resolved open-shell examples support all three tabs. Conventional singly occupied restricted orbitals count as α. Spin-summed spatial orbitals with fractional occupations, including UNO files, supply the total density and atomic charges. Signed UNSO files supply spin density and Mulliken or Löwdin spin populations. Unavailable populations appear as a dash. Atomic charges use the effective nuclear charge when an ECP removes core electrons.

For the supplied OH and formaldehyde inputs, an independent check used ORCA 6.1.1 to export each occupied MO in a 17 × 17 × 17 Cube with spacing 0.04 bohr and origin (0.21, −0.77, 0.33) bohr. Fourth-order central differences of those values gave reference ELF and LOL values at 2,197 interior points per molecule. The largest absolute discrepancies were 5.3 × 10⁻⁵ for ELF and 2.4 × 10⁻⁵ for LOL across the two examples. [ORCA volumetric plots](https://www.faccts.de/docs/orca/6.1/manual/contents/utilitiesvisualization/plots.html)

### Electrostatic potential and charge density

Choose **Real-space fields → ESP on electron density surface → Calculate**. The default surface is the electron density contour at 0.001 e/bohr³. Its shape is interpolated from a 0.20 Å grid with a 3 Å margin. Each vertex is colored by the electrostatic potential evaluated at its Cartesian coordinates. Red denotes negative potential for a positive test charge, white denotes zero and blue denotes positive potential. The default color limits are ±0.05 Eh/e. Changing the limit recolors the existing surface. Changing the density isovalue resamples ESP on the new surface. The displayed minimum and maximum are the sampled potentials before color saturation. Export saves positions in Å, the ESP in Eh/e, RGB values and polygon faces in ASCII PLY.

**Electrostatic potential (ESP)** produces a volumetric Cube of the potential itself. The internal kernel adds the nuclear point-charge potential to the negative Coulomb integral of the full AO electron density. It evaluates the Gaussian products using a Hermite expansion and Boys functions. For ECP wavefunctions it uses the supplied effective nuclear charges and the explicit electrons. If a volumetric ESP grid would hit a point nucleus, the sampler offsets the x lattice and retains the requested margins. The Cube header records the actual origin. [Gaussian integral method](https://www.sciencedirect.com/science/article/pii/002199917890092X) · [ORCA ESP and density surface examples](https://www.faccts.de/docs/orca/6.1/manual/contents/utilitiesvisualization/utilities.html)

| Density field | Quantity |
| --- | --- |
| Electron density | Positive electron number density ρ. |
| Electronic charge density | −eρ, in elementary charges per bohr³. Nuclear charges enter ESP separately as point charges. |
| Alpha and beta electron densities | Spin-resolved densities. Their sum gives ρ and their difference gives the spin density. |
| Electron density gradient magnitude | Magnitude of the analytic gradient of ρ in e/bohr⁴. |
| Electron density Laplacian | Signed ∇²ρ in e/bohr⁵, evaluated using analytic first and second derivatives of the contracted Gaussians. |

Spin-summed spatial orbitals with fractional occupations support ESP, charge density, the density gradient and the Laplacian. Separate α and β fields require spin occupations. A signed UNSO file supplies the spin difference. Reopening a scalar Cube exported by OrcaView restores its field label, units and suggested isovalue.

For the distributed formaldehyde RHF/SVP and OH UHF/def2-SVP wavefunctions, the 0.001 e/bohr³ meshes contained 24,054 and 16,510 vertices respectively. An independent ORCA 6.1.1 `orca_vpot` run on the same coordinates agreed to within 1.5 × 10⁻¹¹ Eh/e across the two meshes. Formaldehyde's sampled range was −0.05971 to +0.04572 Eh/e. The point tests also cover the water def2-QZVPP basis and iodide with a 28-electron effective core. [ORCA potential evaluator](https://www.faccts.de/docs/orca/6.1/manual/contents/utilitiesvisualization/utilities.html#orca-vpot)

### Natural bond orbital kernel

The search starts from the density in an occupancy-weighted natural atomic basis. It recomputes the Rydberg occupations after projecting against the natural minimal basis. It then projects out core orbitals and occupied one-center eigenvectors, searches the remaining two-center blocks and orthogonalizes the selected hybrids on each atom. Diagonalizing each final hybrid pair gives both the bond and antibond. The default occupancy threshold is 95% of a filled channel, or 1.90 e for a closed shell and 0.95 e per spin channel. The natural atomic basis requires spherical d and higher shells and known effective nuclear charges. [Natural atomic orbital construction](https://doi.org/10.1063/1.449486) · [Published bond search procedure](https://www.mdpi.com/1420-3049/26/14/4110)

Each spin channel has a complete orbital basis. The Lewis and non-Lewis electron totals show how much density the chosen one- and two-center structure captures. Multicenter searches and natural resonance theory fall outside this implementation. With complete canonical orbital energies, OrcaView reconstructs the Fock matrix and reports positive-gap E(2) terms of at least 0.5 kcal/mol. It uses a zeroth-order donor population of two in the closed shell and one in each open-shell spin channel. [NBO program manual, second-order perturbation analysis](https://nbo.chem.wisc.edu/nboman.pdf)

The distributed formaldehyde wavefunction comes from ORCA 6.1.1 with the RHF/SVP geometry in its NBO example. The built-in search finds two cores, two oxygen lone pairs and four bonds. The Lewis occupation rounds to 15.89671 e and the p-type oxygen lone pair donates into each C–H antibond with E(2) = 26.11 kcal/mol to the displayed precision. Individual NPA charges differ from the printed reference by at most 0.00016 e for this example. [ORCA 6.1 manual, formaldehyde reference calculation](https://www.faccts.de/docs/orca/6.1/manual/contents/spectroscopyproperties/nbo.html)
