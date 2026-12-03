# OrcaView

OrcaView is a desktop and command-line workbench for ORCA. It connects molecular design, input preparation and analysis of calculation outputs. An energy can be traced to its optimization step and log line, and an atomic property can be displayed on the geometry to which it belongs.

**OrcaView 0.1.0b1** is the first Beta release. It targets ORCA 6.1.1 and provides command-line tools for molecular design, local calculations, result analysis and offscreen export on macOS, Windows and Linux. The Beta series focuses on bug fixes, stability and compatibility. [Release notes and downloads](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b1)

[Desktop manual](docs/MANUAL.en.md) · [CLI manual](docs/CLI.en.md) · [中文桌面手册](docs/MANUAL.zh-CN.md) · [中文 CLI 手册](docs/CLI.md) · [CLI coverage](docs/CLI_COVERAGE.md)

## Install

| Platform | Package | Launch |
| --- | --- | --- |
| Windows x64 | [Portable ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/OrcaView-0.1.0b1-Windows-x64-portable.zip) | Extract into a dedicated folder and open `OrcaView.exe`. |
| macOS on Apple Silicon | [Disk image](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/OrcaView-0.1.0b1.macOS-arm64.dmg) | Drag `OrcaView.app` into Applications. Copy `Examples/` to a writable folder. |
| Linux x86-64 | [Portable tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/OrcaView-0.1.0b1-Linux-x86_64.tar.gz) | Extract and run `./OrcaView` from the extracted folder on a graphical desktop. |

All three packages include the command-line interface, Python, Qt, Open Babel, FFmpeg, the WebGPU renderer and 31 example files. Drawing structures, generating inputs and reading existing results work offline. Running a new calculation requires a separate ORCA installation. The macOS app uses an ad hoc signature. [SHA-256 checksums](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/SHA256UMS.txt) · [macOS opening instructions](https://support.apple.com/en-us/102445)

English is built in. The language pack adds German, Japanese, Simplified Chinese and Traditional Chinese. The color pack provides Contrast, Pastel and Grayscale element palettes. [Language pack](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/OrcaView-Extensions-01-Language-0.1.0b1.zip) · [Color pack](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/OrcaView-Extensions-02-Color-0.1.0b1.zip) · [Installation and authoring](docs/extensions/README.md)

## Molecular structures and geometry

- **Structure import.** Drag a supported local file into the window to open it. OrcaView selects an initial 3D view from the positive axes and the first two octant bisectors to reduce projected atom overlap. Read molecular coordinates and connectivity from XYZ and extended XYZ, MOL/SDF, MOL2, PDB, SMILES and InChI. Extract geometries from supported ORCA, Gaussian, Q-Chem and NWChem inputs, formatted checkpoints and other wavefunction files. CIF and VASP structures with a periodic cell can be imported as finite structures.
- **RDKit and Open Babel.** Open RDKit JSON or CommonChem, choose the molecule to import, and keep its coordinates or pre-optimize a supported structure with Open Babel. The same options are available in the CLI.
- **Online structures.** Search RCSB PDB by accession or keyword, filter entries containing DNA, and save the deposited PDB or PDBx/mmCIF file. A saved entry can open directly in Design with its source recorded.
- **Windows default apps.** Use **Help → Windows default apps…** to register the portable app, then select OrcaView for XYZ or another supported extension in Windows Settings.
- **Orbitals.** Open a Molden wavefunction, a Cube grid or a supported real-valued ORCA 6.1.1 orbital file. The built-in converter writes an individual Molden file for each GBW, QRO, UNO, UNSO, UCO, localized or correlated natural orbital set. Select an orbital to see its occupation and both phases of its isosurface. UNSO spin occupations retain their signs. Small lobes near nuclei use additional wavefunction samples. Atoms and bonds hide the parts behind them during rotation and in exported figures. Choose from four surface quality levels, nine color presets or custom phase colors. [Orbital sets and conversion](docs/ORBITALS.md) · [Surface color menu](docs/images/orbital-colors-zh-Hans.png)
- **Orbital decomposition.** Choose the method and grouping below the orbital list. The contribution table opens to the right of the isosurface. Group by atom, angular momentum or both with Mulliken, Löwdin, Ros–Schuit, Stout–Politzer, Bickelhaupt or natural atomic orbitals (NAO). Hirshfeld and Becke report atomic shares and also work with orbital-amplitude Cube fields. All eight methods run offline. [Methods and requirements](docs/ORBITALS.md#orbital-decomposition) · [OH natural orbitals](examples/orbitals/OH.uno.molden.input) · [OH natural spin orbitals](examples/orbitals/OH.unso.molden.input)
- **Wavefunction analysis.** Map electrostatic potential onto an electron density surface and export the vertex values and colors as PLY. Export ELF, LOL, electrostatic potential, electron and spin densities, the density gradient magnitude or its Laplacian as Cube grids. The built-in natural bond orbital analysis resolves one- and two-center orbitals. Mulliken, Löwdin and natural populations give atomic charges and spin populations. [Wavefunction analysis and numerical checks](docs/ORBITALS.md#wavefunction-analysis)
- **Sketching and measurement.** Build and edit molecules in linked 2D and 3D views. Place carbon rings with 3–12 atoms, benzene or eight aromatic heterocycles. Add atoms and hydrogens, edit bond orders and stereochemical or coordination bonds, and select individual atoms or groups. Edit Cartesian coordinates and bond lengths, measure distances, angles and dihedrals, and inspect the estimated point group and principal axis. Cleaning up a 2D sketch preserves the Cartesian geometry used for the calculation.
- **Proteins and DNA.** Retrieve deposited coordinates by PDB ID, or build an idealized peptide or complementary DNA duplex from a sequence offline. The left Design pane switches between Ribbon and Cartoon, follows rotations in the right pane and has independent framing and zoom. The left pane shows the current 3D geometry and geometry optimization is available in the right pane. Both views zoom to 8× for close inspection. The 3D preview, molecular clipboard and ORCA input use the complete set of atoms.
- **Complexes and pre-optimization.** Rotate, translate, copy and paste individual molecules while preserving their internal geometry. Mark intra- or intermolecular hydrogen bonds between an explicit hydrogen and an acceptor. Open Babel provides MMFF94 or UFF pre-optimization for supported neutral singlets, with optional distance and angle restraints on marked hydrogen bonds. Fragment edits and pre-optimization can be undone and redone. [Molecular design guide](docs/CLI_DESIGN.md)

![Natural occupation and NAO contributions by atom and angular momentum for orbital 2 of OH](docs/images/orbital-decomposition-zh-Hans.png)

![Formaldehyde electrostatic potential on the 0.001 e/bohr³ density surface, with the negative oxygen end in red](docs/images/formaldehyde-esp-zh-Hans.png)

## ORCA inputs and local calculations

- **Methods and jobs.** The catalog contains 568 named presets in 45 method families and 417 selectable orbital basis sets. It covers Hartree–Fock and DFT, semiempirical and tight-binding methods, perturbation theory, coupled cluster, multireference methods and excited states. Available job types depend on the method and include single points, geometry and transition-state optimization, frequencies, combined optimization and frequencies, and intrinsic reaction coordinates. [Method catalog and job coverage](docs/ORCA_METHODS.md)
- **Calculation settings.** Set charge, multiplicity, reference wavefunction, orbital and auxiliary basis sets, integral approximations, dispersion, solvation, SCF convergence, process count and memory per process. Method-specific controls expose active spaces, excited-state roots and local-correlation thresholds where applicable. Advanced input blocks expose additional settings for the selected method and job.
- **Input editing.** Select geometry optimization thresholds such as `TightOpt` and DLPNO presets such as `TightPNO`, or enter them in the preview to normalize their spelling. The editable ORCA preview keeps supported single-job keywords, coordinates and panel settings in sync. The editor reports entries it cannot map to the panel. A separate native input editor can open, edit and save custom decks. The manual index locates ORCA 6.1.1 sections by topic or keyword.
- **Local execution.** On macOS, Windows and Linux, the command-line runner stages a fixed copy of the input and its companion files in a separate directory for each attempt. It runs a user-supplied ORCA executable, records output and execution status, and supports time limits and cancellation. Resource inspection reports processor and memory limits and recommended settings for the host. [Execution and resource options](docs/CLI.en.md#prepare-and-run-a-calculation)

## Calculation results and atomic properties

- **Output inspection.** Read ORCA logs and outputs to inspect job context, termination status, reported coordinates and scalar properties. Repeated observations retain their units, job or optimization step and source line. Recognized properties include SCF, final and selected correlation energies, the T1 diagnostic, frontier orbital energies and gaps, dipole moments, static polarizabilities, rotational constants, thermochemical quantities and selected solvation terms. A log can be inspected even when it has no usable molecular geometry. [ORCA output coverage](docs/ORCA_LOG_COVERAGE.md)
- **Optimization history.** Plot the energy at each geometry optimization step in Eh or relative to the first step in mEh. Select a point to read its energy and source line. A separate marker identifies the final stationary-point evaluation.
- **Atomic populations.** Display atom-resolved electron populations, spin populations and charges for the Mulliken, Löwdin, Hirshfeld and MBIS analyses available in the output, plus CHELPG fitted charges. Each dataset retains its atom identities, geometry and source records. Display values beside atoms, color atoms by value, or combine both with a scale legend. As you change the view, labels move into nearby gaps to keep bonds visible. Structure exports use the same placement.
- **Color scales.** Choose red–white–blue, blue–white–red, rainbow or black–white. Edit or reverse colors, set decimal precision and choose automatic, zero-symmetric or manual limits with an adjustable midpoint. Reusable presets let several structures share the same scale. [Results and data export](docs/CLI_RESULTS.md)

## Vibrational, electronic and NMR spectra

- **Vibrational modes.** Play a mode on its reference geometry using the Cartesian displacements in the ORCA output. Select a mode by number and frequency, including imaginary frequencies. Adjust the camera, displacement amplitude and speed, then export the motion as a looping GIF or an H.264 MP4. Saved projects retain the reference coordinates and vectors. [Optimization and vibrational modes](docs/CLI_RESULTS.md#optimization-and-vibrational-modes)
- **Vibrational and electronic spectra.** Inspect mode frequencies, IR intensities and Raman activities. Plot UV/visible absorption from oscillator strengths and circular dichroism from signed rotatory strengths. Choose a printed table when the output contains multiple spectra. Optical plots support wavelength, electronvolts and wavenumbers.
- **Line shapes and axes.** Show sticks, a broadened curve or both. Controls include Gaussian, Lorentzian and pseudo-Voigt profiles, width, sampling density, normalization, axis range and direction. Numerical exports include the original table, stick positions and strengths, or the sampled curve.
- **NMR.** Inspect isotropic shielding and anisotropy by nucleus. Plot one element at a time on an absolute shielding scale, or supply a reference shielding to obtain chemical shifts. Coincident signals are weighted by the number of nuclei. The one-dimensional profile represents uncoupled sites. Printed spin–spin couplings are available separately as signed J values by atom pair in hertz. [Spectral data and plotting options](docs/CLI_RESULTS.md#spectra)

## Projects, figures and batch processing

- **Project history.** A project preserves calculation settings, geometry revisions, atom identities, bonds, the independent 2D sketch, imported result datasets and source records. Saved revisions and result geometries can be brought back into the editor for further work. Projects with hydrogen-bond annotations require a63 or later. Projects that store normal-mode vectors require a64 or later.
- **Structure and spectrum figures.** Choose ball-and-stick, space-filling, stick or wireframe models, adjust atom and bond sizes, and control labels, element colors and viewing orientation. Export a 2D sketch, 3D view or spectrum as PNG, JPEG, BMP or vector PDF. Structure export also offers image size, framing and transparent-background settings.
- **Command line.** Create or convert projects, export XYZ, apply sequences of geometry edits, generate ORCA inputs, run local jobs and read results in batch. JSON preserves dataset metadata and source records. CSV and TSV expose coordinates, atomic values and property series for downstream analysis. Offscreen rendering produces structure figures and spectrum PNGs on machines with the Qt rendering dependencies. [Batch commands](docs/CLI.en.md) · [Design operations](docs/CLI_DESIGN.md) · [Result formats](docs/CLI_RESULTS.md)

## Source and validation

The core and CLI support Python 3.9 and later. In a virtual environment, run the following commands from the repository root.

```sh
python -m pip install -e ".[gui]"
python -m orcaview gui
python tools/run_tests.py -q
```

The complete regression suite lives in `tests/` and reads the published ORCA fixtures directly. The validation record includes reference ORCA 6.1.1 outputs and package checks for individual releases. Desktop builds use CPython 3.13. Windows packaging requires Go 1.23 or later. On Apple Silicon, install PyInstaller 6.22.3 and run `python packaging/macos/build.py`. [Documentation index](docs/README.md) · [Validation record](docs/PUBLIC_VALIDATION.md) · [Linux and Windows build instructions](packaging/desktop/README.md) · [Batch CLI guide](docs/CLI.en.md)

Use **Help → Check for Updates…** for subsequent releases. On macOS, versions through 0.1.0a55 require a one-time manual replacement from the DMG. On Windows, versions through 0.1.0a42 require a one-time manual installation of the single-file package.

The updater replaces the whole dedicated installation folder on Windows and Linux, or the `OrcaView.app` bundle on macOS. Keep projects and customized examples outside the installation folder. On Windows, open the new version once after upgrading. It removes the old updater’s verified `.previous` folder and lock, restores the packaged examples, and retries interrupted cleanup. Personal files found while repairing a legacy update are saved beside the installation in `<installation>.recovered-files-…`. A stock installation leaves no recovery folder.

For a paper using OrcaView, cite the software version used to prepare the inputs or figures and report the ORCA version and electronic-structure settings for the calculation. [Software citation](CITATION.cff)

OrcaView is distributed under the MIT license. Bundled third-party libraries have their own licenses. [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [FFmpeg and x264 sources and build records](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/OrcaView-ThirdParty-FFmpeg-0.1.0b1.zip)
