# OrcaView release validation

## 0.1.0a85

ORCA 6.1.1 `orca_vpot` evaluated the electrostatic potential at every vertex of the 0.001 e/bohr³ electron density surfaces for formaldehyde (RHF/SVP) and OH (UHF/def2-SVP). The maximum absolute difference across all 40,564 vertices was below 1.5 × 10⁻¹¹ Eh/e. The Apple Silicon package reproduced the formaldehyde surface from both GBW and Molden input. The exported PLY includes the potential and RGB color at each vertex. [Field definitions and reference calculations](ORBITALS.md#electrostatic-potential-and-charge-density) · [Numerical regression tests](../tests/test_electrostatic_fields.py)

The independent one- and two-center natural bond orbital analysis reproduced the published formaldehyde Lewis occupation (15.89671 e) and oxygen lone-pair donation into the two C–H antibonds (26.11 kcal/mol each). Open-shell tests also compare Mulliken and Löwdin spin populations for OH with ORCA output. [Natural bond orbital kernel](ORBITALS.md#natural-bond-orbital-kernel) · [Wavefunction tests](../tests/test_wavefunction_analysis.py)

## 0.1.0a80

The Windows launcher embeds ten sizes of the OrcaView icon, from 16 to 256 pixels. The Windows package check asks the Shell to extract each size and compares its pixels with the corresponding icon file. It also reads the display name from the launcher's string resource. [Package checks](../packaging/check_release_extensions.py)

The native Windows window tests read the small and large icon handles and the taskbar properties for the permanent portable launcher. They also exercise closing the window and opening it when the Shell property store is unavailable. [Taskbar tests](../tests/test_windows_taskbar.py)

## 0.1.0a79

On an Apple M4, the Fe–N₄–O Molden benchmark (ORCA orbital 185, isovalue 0.05) generated the standard surface in 165 ms and the best surface in 475 ms. Version a78 took 646 ms and 1,507 ms respectively. Building the 1,437-function AO overlap matrix took 82 ms, down from 4.91 s. These figures are medians of three runs. The maximum change in an overlap matrix element was 3.34 × 10⁻¹⁶ or less.

All four mesh qualities retained their face connectivity. CPU images, Metal images and rasterized vector PDFs matched a78 pixel for pixel at the tested molecular view for standard and best quality. The regression suite includes mixed Cartesian and spherical shell ordering, signed Cube thresholds and bond cutoffs. [Orbital analysis tests](../tests/test_natural_orbitals.py) · [Cube tests](../tests/test_cube_orbitals.py) · [Geometry tests](../tests/test_core.py)

## 0.1.0a78

**Orbital surfaces.** A synthetic Molden wavefunction combines two compact Gaussians near one another with a distant diffuse fragment. The standard, smooth and best grids resolve the compact lobe to within 0.008 Å of its analytic radius. The test counts two incident faces on every mesh edge and checks that the three settings progressively increase the number of vertices on the lobe. [Gaussian surface tests](../tests/test_molden_orbitals.py) · [Cube surface tests](../tests/test_cube_orbitals.py)

**Molecular depth.** A plane passing through an atom sphere and an inclined bond tests both visible and hidden regions. The CPU renderer and vector painter check the same points at two display scales. The test also runs on hardware when available. The native Apple Silicon check exercised the Metal renderer. [Rendering and workspace tests](../tests/test_orbital_workspace.py)

**Decomposition layout.** The method and grouping sit below the orbital list, with contributions to the right of the surface. The OH example was checked in English, German, Japanese, Simplified Chinese and Traditional Chinese at three window sizes. Its orbital 2 oxygen p contribution by NAO is 69.570%. [Example wavefunction](../examples/orbitals/OH.uno.molden.input) · [Workspace screenshot](images/orbital-decomposition-zh-Hans.png)

Run the 824 regression tests from the repository root with `python tools/run_tests.py`. The [release workflow](../.github/workflows/release-extensions.yml) checks the published packages on macOS, Windows and Ubuntu. The [fixture manifest](../artifacts/public/validation/public-fixtures.json) records the SHA-256 digests of the public ORCA reference outputs.

## 0.1.0a76

The [a76 validation record](history/validation-a76.md) covers agreement with ORCA's converters, comparison with PySCF and packaged orbital analysis. Earlier checks are in the [validation history through a75](history/validation-a24-a75.md).
