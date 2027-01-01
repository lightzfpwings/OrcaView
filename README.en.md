<img align="right" src="images/orcaview.png" width="80" alt="OrcaView">

# OrcaView for ORCA quantum chemistry

**English** · [简体中文](README.zh-CN.md)　|　[Home](README.md) · [Download Beta 11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) · [All versions](HISTORY.md)

OrcaView is a desktop application and command-line toolkit for preparing ORCA calculations and interpreting their results. Select a step on an optimization curve to inspect the structure, energy, convergence criteria and original output lines together. Use that structure to start another calculation, or export the coordinates and a table of results for a script.

The desktop and command line share the same project format. **You can explore all the examples on this page without running ORCA.** New quantum chemistry calculations require a separate ORCA installation.

[Installation](#installation) · [Water example](#inspect-a-water-calculation) · [Input](#prepare-a-calculation) · [Results](#results-and-reaction-paths) · [Orbitals](#orbitals-and-wavefunctions) · [Spectra](#spectra) · [CLI](#command-line) · [Validation](#validation) · [Citation](#citation-and-support)

## Installation

**Beta 11** · `0.1.0b11` · 25 December 2026 · [Changes and release files](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11)

| System | Package | First launch |
| --- | --- | --- |
| Windows x64 | [Portable ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Windows-x64-portable.zip) | Extract the entire ZIP into a dedicated folder. Keep `Examples` beside `OrcaView.exe` and open the executable. |
| macOS on Apple Silicon | [Disk image](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11.macOS-arm64.dmg) | Open the DMG, drag `OrcaView.app` to Applications and copy `Examples` to a writable folder. The app is ad hoc signed and has not been notarized by Apple. |
| Linux x86-64 | [Portable tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Linux-x86_64.tar.gz) | Extract the archive and run `./OrcaView` from that directory on a graphical desktop. Qt needs the system graphics and desktop libraries. |

Each package includes the desktop app, command line and 31 example files. Choose the platform package under **Assets**. GitHub’s automatic **Source code** archives contain the download repository at that tag. Check the package against [`SHA256UMS.txt`](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt) from the same release.

<details>
<summary>Verify a download, set Windows defaults or install extensions</summary>

- **Checksums.** Run the command for your system from the download directory and match the full digest to the filename in the manifest.

  | System | Command |
  | --- | --- |
  | PowerShell | `Get-FileHash -Algorithm SHA256 .\OrcaView-0.1.0b11-Windows-x64-portable.zip` |
  | macOS | `shasum -a 256 OrcaView-0.1.0b11.macOS-arm64.dmg` |
  | Linux | `sha256sum OrcaView-0.1.0b11-Linux-x86_64.tar.gz` |

- **Windows defaults.** Right-click a supported file and select **Open with → Choose another app**. Choose the extracted `OrcaView.exe` and select **Always**. To register OrcaView as a candidate for common file types, use **Help → Windows default apps…** and choose each default in Windows Settings.
- **Interface language.** English is built in. Extract the [language pack](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-01-Language-0.1.0b11.zip), open **View → Interface language…** and select the extracted `languages` folder. Choose Simplified Chinese, Traditional Chinese, German or Japanese, save and restart. Keep that folder in place.
- **Element colors.** Extract the [color pack](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-02-Color-0.1.0b11.zip). In **View → Molecular appearance…**, import a JSON file from `colors` and save the settings.

</details>

**Updating.** Save projects outside the installation folder, close other instances and choose **Help → Check for Updates…**. Check the destination before replacing files. For **Beta 6 on any platform**, **Windows Alpha 42 or earlier** and **macOS Alpha 55 or earlier**, download a new package manually. Keep copies of any examples you have modified.

## Inspect a water calculation

1. Open `Examples/water-opt-freq.out` in **Result**. Select **E(SP)** to show the energy history.
2. Compare the entries for optimization step 4 and the final evaluation. Both round to **−76.32127 Eₕ** at five decimal places. The frame and log line identify which record you are reading.
3. Open **Optimization curve…** and double-click a point to inspect its geometry. Select a numbered step to compare gradients and displacements with their convergence thresholds.
4. Use **Vibrational modes…** to animate a normal mode, or **Continue in Input** to prepare a new job. Check the recovered geometry, charge, multiplicity and method before running it.

![Water in Result with the energy history on the right and infrared spectrum on the left](images/beta11-water.png)

| Calculation record | Frame | Energy (Eₕ) | Log line |
| --- | ---: | ---: | ---: |
| Optimization step 4 | 4 | −76.321265664267 | 2196 |
| Final energy evaluation | 5 | −76.321268537024 | 2941 |

These frame numbers refer to this example. The separate final evaluation has no new set of optimization thresholds.

## Prepare a calculation

**Build the geometry in Design.** Draw a molecule in 2D, edit 3D coordinates or pre-optimize a starting structure with Open Babel. The sketch and 3D coordinates remain separate. You can also assemble fragments, inspect hydrogen bonds, build proteins or DNA and retrieve entries from the RCSB Protein Data Bank.

![A water dimer in Design with a 2D sketch, 3D model and hydrogen bond](images/beta11-design.png)

**Choose calculation settings.** Open `Examples/water.xyz` and switch to **Input**. Set the charge, multiplicity, method, basis, solvent and job type. Review the editable ORCA preview, including any native blocks. Check the core count and memory per process against the host. Export the `.inp` file or save a `.oview.json` project.

**Match the engine.** New jobs default to ORCA 6.1.1. For 7.0.0, change **Target ORCA version** in Calculation settings or use `--orca-version 7.0.0`. To run locally, point the `run` command at the matching ORCA executable. Each attempt has a separate folder for the input, output and status. A project records geometry revisions, atom identities, selected frames and input settings. Keep the original logs, wavefunctions and companion files with the project when moving it.

## Results and reaction paths

| Open | What to look for |
| --- | --- |
| Single-frame XYZ or ORCA `.out` / `.log` | **Result** shows the geometry and available properties. Inspect normal termination, SCF convergence and geometry convergence separately. Interrupted runs can contain useful partial frames. |
| Multi-frame XYZ, a scan, IRC or NEB trajectory | Move through frames, scan points or path images. Compare the geometry at a selected point with its energy and select **Use this frame for a new task** to open a separate input window. |
| `Examples/hydroxyl-populations.out` | Open **Atomic populations…**. Choose a printed charge or spin dataset and display labels, atom colors or both. Save a common color scale to compare structures. |
| MOL, SDF, MOL2, PDB, mmCIF, RDKit JSON or CommonChem | Inspect the selected molecule and coordinates before editing. For an online structure use **File → Download PDB or DNA…** and keep the downloaded original. |

For a log with several calculations, choose the job that produced the result you want. Record its source lines, especially when step numbers repeat. An imaginary frequency needs interpretation in the context of the intended stationary point.

## Orbitals and wavefunctions

![Electrostatic potential mapped onto the electron density surface of formaldehyde](images/formaldehyde-esp.png)

Open `Examples/Orbitals/formaldehyde.molden.input`. In **Orbitals → Wavefunction analysis…**, choose the electrostatic potential on the electron density surface. Compare the oxygen and hydrogen ends using the same color scale. Export a surface as PLY or a scalar field as Gaussian Cube.

- **Orbitals.** Choose a spin channel and orbital, then compare both phases at a fixed isovalue. Use `Examples/Orbitals/OH.molden.input` for an open-shell example. Inspect `Examples/Orbitals/water-homo.cube` as a grid.
- **Composition and bonding.** The eight decomposition choices are Mulliken, Löwdin, SCPA, Stout–Politzer, Bickelhaupt, NAO, Hirshfeld and Becke. Available methods depend on the data. Inspect localized bonds, density, spin density, the density Laplacian, ELF and LOL from suitable wavefunctions.
- **File support.** The built-in reader handles supported real-valued ORCA GBW, QRO, UNO, UNSO and UCO data. For other layouts, use a compatible `orca_2mkl` or a matching Molden conversion. A scalar Cube alone cannot supply all wavefunction analyses.

## Spectra

![Electronic circular dichroism with signed transitions and a broadened spectrum](images/cd-spectrum.png)

| Example in `Examples` | Try this |
| --- | --- |
| `water-raman.out` | Compare IR and Raman intensities. Choose the frequency group and animate a mode when its geometry and displacement vectors are available. |
| `peroxide-uv-cd.out` | Compare UV–Vis absorption with electronic circular dichroism (ECD). Check the sign of each transition before and after broadening. |
| `water-nmr.out` | Inspect the shielding for each nucleus. Record the reference used if you convert shieldings into chemical shifts. |

For results with vibrational circular dichroism (VCD), inspect the signed contributions. Adjust the line shape and width, then export the figure and numerical data together. Record the units and broadening settings.

## Command line

Work in a fresh, writable directory containing a copy of `Examples`. Replace `orcaview` with the executable path. The Windows and Linux examples below assume the executable is in your current directory. Otherwise use its full path. In PowerShell, put `&` before a quoted executable path.

| Windows PowerShell | macOS | Linux |
| --- | --- | --- |
| `.\OrcaView.exe` | `/Applications/OrcaView.app/Contents/MacOS/OrcaView` | `./OrcaView` |

### Trace an energy and export the selected geometry

The first command lists the five frames in the water example. The next three write an optimization table, the final geometry and a relative energy plot.

```sh
orcaview results Examples/water-opt-freq.out --frames
orcaview results Examples/water-opt-freq.out --optimization --format csv -o energy.csv
orcaview results Examples/water-opt-freq.out --frame 5 --format xyz -o final.xyz
orcaview curve Examples/water-opt-freq.out opt.pdf --kind optimization --relative
```

### Create an input and analyze existing files

The first pair saves a project targeting ORCA 7.0.0 and writes its input. The next pair exports a broadened IR curve and calculates the Löwdin composition of the OH β HOMO. For this example, oxygen contributes about 97.26% and hydrogen 2.74%.

```sh
orcaview project Examples/water.xyz --method B3LYP --basis def2-SVP --job OPT --cores 4 --orca-version 7.0.0 -o water.oview.json
orcaview preview water.oview.json -o water.inp
orcaview spectrum Examples/water-raman.out --table ir --format curve --fwhm 18 -o ir.csv
orcaview wavefunction composition Examples/Orbitals/OH.molden.input --orbital HOMO --spin beta --method lowdin
```

### Prepare a five-point O–H scan

The scan spans 0.96–1.16 Å. The command creates `water-scan`. Choose a new output directory name if you repeat the scan. Inspect the generated input before running ORCA. The help commands list the other workflows and wavefunction tools.

```sh
orcaview workflow prepare scan Examples/water.xyz --coordinate bond --atoms 1,2 --start 0.96 --stop 1.16 --steps 5 --method HF --basis STO-3G --cores 1 -o water-scan
orcaview workflow prepare --help
orcaview wavefunction --help
```

## Validation

Beta 11 provides 101 command-line operations, including 49 preparation workflows for tasks such as scans, NEB-TS, excited states, active spaces, QM/MM and solvation. The standard package passed preparation and readback checks for 48 workflows. Generating conformers from SMILES or SDF requires the optional RDKit backend. The standard package can import RDKit JSON and optimize structures with Open Babel.

| Release check | Scope |
| --- | --- |
| Input generation | 564 presets, 1,212 method and job combinations, 29,082 generated input variants. These counts measure input generation only. |
| ORCA execution | Eight workflows ran with each of ORCA 6.1.1 and 7.0.0. The method catalog and manual index follow 6.1.1. The checks cover selected 7.0.0 workflows. |
| Desktop distribution | Native package checks on Windows x64, Apple Silicon and Linux x86-64. The bundled tools target finite molecular systems. |

## Citation and support

**OrcaView by lightzfpwings** first shipped on [20 November 2026](HISTORY.md#first-release). [GH Archive](HISTORY.md#gh-archive) independently recorded Alpha 89 on 1 December. This project is independent of other projects using the same name. Cite the release you used and record the ORCA version separately.

> lightzfpwings and OrcaView contributors (2026). *OrcaView* (version 0.1.0b11) [Computer software]. [GitHub release](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11).

**ChemRxiv preprint**　Cite the preprint when discussing OrcaView’s design, workflows or validation results.

> Zhang, F., & Guo, Z. (2026). *OrcaView: Linking ORCA Calculations to Molecular Geometries and Offline Wavefunction Analysis* (Version 1) [Preprint]. ChemRxiv. [10.26434/chemrxiv.15015339/v1](https://doi.org/10.26434/chemrxiv.15015339/v1)

**Beta 11 reproducibility data**　If you use the archived examples, verification benchmarks or release records, cite the dataset separately.

> Zhang, F., & Guo, Z. (2026). *OrcaView: Reproducibility Archive, Verification Benchmarks, and Release Provenance Records* (0.1.0b11) [Data set]. Zenodo. [https://doi.org/10.5281/zenodo.25721187](https://doi.org/10.5281/zenodo.25721187)

[Download BibTeX](https://zenodo.org/records/25721187/export/bibtex) · [Browse all archive versions](https://doi.org/10.5281/zenodo.25721186)

[Report a problem](https://github.com/lightzfpwings/OrcaView/issues) with your platform, version, selected job or frame and a minimal example with private data removed. Include the relevant output lines if available.

OrcaView’s own software uses the [MIT License](LICENSE). Keep the copyright and permission notices with copies or substantial portions. Bundled components retain their own licenses. ORCA is distributed separately.

[Home](README.md) · [Citation file](CITATION.cff) · [Release history](HISTORY.md) · [Qt, Open Babel and runtime notices](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources) · [FFmpeg and x264](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-ThirdParty-FFmpeg-0.1.0b11.zip)
