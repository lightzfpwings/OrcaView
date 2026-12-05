# OrcaView desktop user manual

[简体中文](MANUAL.zh-CN.md) · [English command-line manual](CLI.en.md) · [Documentation index](README.md)

OrcaView connects molecular design, ORCA input preparation and analysis of calculation outputs. The instructions apply to OrcaView 0.1.0b4, which uses the ORCA 6.1.1 method catalog. You can design, prepare input and read existing results without an ORCA installation. Install ORCA separately to run calculations.

## Install and launch

Download the package for your platform and `SHA256UMS.txt` from the same release. Compute the package's SHA-256 and compare it with the matching filename in the manifest. Keep the package and a writable working directory separate. [GitHub releases](https://github.com/lightzfpwings/OrcaView/releases)

| Platform | Install and launch | Verify the package |
| --- | --- | --- |
| Windows x64 | Extract the entire portable ZIP to a dedicated folder, then open `OrcaView.exe`. Keep `Examples` beside the application as supplied. | In PowerShell, `Get-FileHash -Algorithm SHA256 'C:\Downloads\package.zip'`. |
| macOS on Apple Silicon | Open the ARM64 DMG, drag `OrcaView.app` into Applications and copy `Examples` to a writable folder. The app uses an ad hoc signature. [Apple’s instructions for opening an app](https://support.apple.com/en-us/102445) | In Terminal, `shasum -a 256 /path/to/package.dmg`. |
| Linux x86-64 | Extract the tar.gz into a dedicated folder and run `./OrcaView` from that folder on a graphical desktop. Qt requires glibc 2.28 or newer and the system graphics and desktop libraries. | `sha256sum /path/to/package.tar.gz`. |

The desktop packages bundle Python, Qt, Open Babel, FFmpeg and the examples. On Debian or Ubuntu, a missing Qt desktop plugin dependency may require `libxcb-cursor0`, `libxkbcommon-x11-0`, `libegl1` or `libgl1`. For SSH, servers and batch jobs, start with the [command-line manual](CLI.en.md). Source installs support Python 3.9 or later for the core and use `python -m pip install -e ".[gui]"` in a virtual environment for the graphical dependencies. [Build and runtime details](../packaging/desktop/README.md)

### Windows default apps

Extract OrcaView to the permanent folder you want to keep. In OrcaView choose **Help → Windows default apps…** to register the portable executable for the current user. In Windows Settings choose OrcaView for `.xyz` and the other offered extensions you want to open by default. If you move the executable, repeat registration from the new location. [Microsoft's Default apps guide](https://support.microsoft.com/windows/change-default-apps-in-windows-e5d82cad-17d1-c53b-3505-f10a32e1894d)

## First project

1. From the writable copy of `Examples`, open `water.xyz` with **File → Open file…** or by dragging it into the window. The initial workspace is **Result**. Use **Design** to edit the structure.
2. In **Input**, select a single-point job, a method and an appropriate basis. For a small tutorial calculation you can use HF and STO-3G, with charge `0` and multiplicity `1`. Check the electronic state, process count and memory before exporting. Click **Export .inp** to write the input.
3. Use **File → Save project…** to save a `.oview.json` file in your working directory. You can analyze the included `water-sp.out` or `water-opt-freq.out` immediately. To run a new calculation from OrcaView, use `run` with the absolute path to your separately installed ORCA executable. [Local execution and attempts](CLI.en.md)
4. Open the output in **Result** and select an observation to inspect its units, geometry and source lines. For the optimization example, use **Optimization curve…** to inspect energies and **Vibrational modes…** to animate a selected mode.

Use `Ctrl+O` and `Ctrl+S` on Windows and Linux, or `⌘O` and `⌘S` on macOS, for opening a file and saving the active project. The **Calculation → Find method…** shortcut is `Ctrl+K` or `⌘K`.

## Open, save and organize data

| File or task | How to open it or where to look |
| --- | --- |
| `.oview.json` | **File → Open project…** restores the project and recorded revisions. Keep the referenced outputs and wavefunction files with an archived project for later inspection. |
| XYZ and extended XYZ | **Open file…** recognizes content as well as conventional names. A single frame opens in **Result**. A valid sequence of frames opens the trajectory viewer in **Result** even under a different filename. |
| MOL, SDF, MOL2, PDB, SMILES and InChI | **Open file…** extracts structure. Open Babel handles the formats that need it. A 2D input can generate a 3D starting conformer. Typical structure imports of these formats open in **Input**, with **Design** available for editing. |
| RDKit JSON and CommonChem | Open the exported structure. Select a molecule record and choose whether to optimize its 3D geometry with Open Babel. |
| PDBx/mmCIF | Open deposited macromolecular coordinates, including `.cif` files with a PDBx header. The editor displays finite Cartesian coordinates. |
| Quantum chemistry input and related structure files | **Open file…** can extract supported coordinates from ORCA, Gaussian, Q-Chem and NWChem inputs, Gaussian formatted checkpoints and supported orbital formats. For ORCA decks that need lossless text editing, use **File → Edit native ORCA input…**. |
| CIF, VASP and other supported structures with a periodic cell | Confirm removal of periodicity only when you intend to analyze a finite structure. Save the finite project separately and keep the original cell data. |
| ORCA `.out` and `.log` | **Open file…** or **Import results** opens a usable geometry and report in **Result**. **Read ORCA output summary…** can show a separate report while retaining the active project. Some logs support inspection without an importable geometry. |
| Molden, Cube and supported ORCA orbital binaries | Opens **Orbitals** when data are available. For ORCA files, choose whether to open an existing Molden conversion or convert and open the source. |

A project stores the active structure, stable atom identities, bond annotations, calculation settings, geometry revisions, an independent 2D layout when present and associated data and provenance. Keep originals, companion files and calculation outputs in the working directory. A linked Molden or Cube file is checked against its recorded content digest on reopen. Preserve a matching copy if you relocate the project. Save a new project copy before using a result frame as a starting point for a different calculation.

### RDKit files and online structures

OrcaView recognizes `.rdkit`, `.rdjson`, `.rdkitjson` and `.commonchem` JSON files, as well as ordinary `.json` files with an RDKit or CommonChem header. The import dialog keeps existing coordinates by default and offers Open Babel minimization. A graph-only structure can receive a 2D layout. A structure with stereochemistry needs a 3D conformer before minimization. Add the hydrogens you need in RDKit before exporting. This workflow reads the JSON interchange produced by RDKit. [RDKit JSON formats](https://www.rdkit.org/docs/RDKit_Book.html#json-support)

Choose **File → Download PDB or DNA…** to enter a PDB accession or search by keyword. Select **Contains a DNA polymer** to filter for entries containing DNA. Download the original PDB or PDBx/mmCIF coordinate file and choose whether to open it in Design. Use mmCIF for entries without a legacy PDB file. The downloaded file contains the deposited entry, including other chains and ligands when present. For an archive with several structural models or alternate coordinates at the same atom site, save the whole file and export one model and conformation for opening in OrcaView. The DNA and protein builders in Design can also extract the corresponding polymer from the first deposited model or generate an idealized structure from a sequence. [RCSB PDB file services](https://www.rcsb.org/docs/programmatic-access/file-download-services)

## Design structures

### Sketch, measure and edit

- **Design** shows a molecular sketch on the left and a 3D preview on the right. Pick an element or bond tool to place or edit atoms and bonds. The ring menu includes carbon rings, benzene and aromatic heterocycles. The bond menus include coordination and stereochemical styles.
- Use the selection tool to click a bond or Shift-click two atoms in order to measure their distance. In the 3D pane, Shift-drag to add atoms inside a rectangle to the selection. Use the coordinate and bond-length controls to edit values in ångströms. For acyclic bonds, the bond length tool translates the moving side together. Choose the fixed endpoint first. For angles, dihedrals or scripted distance measurements, use the CLI `measure` edit. [Measurement commands](CLI_DESIGN.md)
- Click **+H** and then an atom to attach one hydrogen. Double-click **+H** to fill missing hydrogens where supported. Verify the electronic state after changing atoms. Use **Undo** and **Redo** to review edits.
- **Clean up 2D** tidies the sketch while preserving the physical 3D coordinates. **Optimize 3D** uses Open Babel MMFF94 or UFF for supported bonded neutral singlets. Inspect the resulting geometry and the force field reported by OrcaView before preparing a calculation.
- Select a molecule and hold Alt (Option on macOS) while left-dragging to rotate that bonded component or right-dragging to translate it. Release to commit or press Esc to cancel. `Ctrl+C` and `Ctrl+V` (macOS `⌘C` and `⌘V`) copy and paste the selected molecule within compatible Design sessions. Noncovalent hydrogen-bond contacts keep the partners independently selectable.
- To prepare a hydrogen-bonded complex, choose **Hydrogen bond** from the single-bond menu, then click an explicit donor hydrogen and an acceptor. **Optimize H-bonds…** relaxes the participating structures and uses the indicated H···A distance and D–H···A angle as restraints. Check the input geometry and electronic state before handing off to ORCA.

![Hydrogen-bond annotation and restrained pre-optimization in Design](images/hydrogen-bond-design.png)

### Orient the view

Left-drag in a 3D viewport to rotate the camera, right-drag to pan and scroll to zoom. Use **X**, **Y** or **Z** to look from the corresponding positive displayed axis. **Reset view** fits the active structure. On import, 3D previews can choose among positive axes and the first two octant bisectors to reduce projected overlap. The rotation field accepts 0–360° and starts at 15° per button press. Type an angle or use the step arrows, then use the rotation buttons to turn about the displayed camera axes. Hover over a numeric stepper to see the permitted range. Camera gestures change the view and Alt/Option fragment gestures edit the coordinates.

### Protein and DNA

Open a local PDB file, or click **Protein…** or **DNA…**. The builder accepts a PDB ID, a plain sequence or a single FASTA record. A PDB ID retrieves deposited coordinates through RCSB and requires network access. Sequence generation works offline. For protein, use standard one-letter amino acid codes. For DNA, use A, C, G and T in 5′ to 3′ order. The builder forms an idealized peptide or a complementary antiparallel DNA duplex. Review missing hydrogens, termini, charge and multiplicity before compiling a calculation.

The left pane offers **Ribbon** and **Cartoon** views. Rotation in the right pane updates the left pane’s orientation. Pan and zoom are independent. Both panes zoom up to 8× relative to their fitted size. Use **Fit view** in the left pane and **Reset view** in the right pane to restore framing. **Clean up 2D** is disabled in polymer mode. The right pane's **Optimize 3D** can be used when the structure meets the force-field requirements. The full geometry includes the atoms outside the drawn backbone. Use CLI `render` with `--view ribbon` or `--view cartoon` for a standalone backbone figure. [Design commands](CLI_DESIGN.md)

## Prepare and run calculations

1. Open **Input** and set charge, multiplicity, method and job type. Confirm the orbital and auxiliary bases, reference wavefunction, SCF controls, dispersion, solvation and any relevant method-specific fields. Search with **Calculation → Find method…**. The list of job types depends on the chosen method.
2. Set the cores and memory per ORCA process. The defaults for a new calculation are 16 cores and 4096 MB per process. Use values suitable for the actual host. `orcaview resources` displays detected limits and recommended values. Parallel execution also requires the environment specified by your ORCA installation.
3. Review **ORCA input preview**. Supported edits to a single-job input synchronize with the form. Review validation feedback before exporting and press Esc to discard an unapplied invalid edit. Open **Edit native ORCA input…** for custom decks, unsupported directives or other edits that must stay in the original text.
4. Export `.inp` and keep the project and any required coordinate or orbital companions. Run the calculation with ORCA or use OrcaView `run` on macOS, Windows or Linux. OrcaView creates a separate attempt folder containing staged input, output and status. The CLI supports timeouts, history, artifacts and cross-terminal cancellation. Managed `--native` execution supports a single independent ORCA job. Use ORCA directly for dynamic Compound scripts, multi-job native scripts and external includes.
5. Open the output and read termination and convergence information before interpreting the result. Use **Help → ORCA 6.1.1 manual…** to locate ORCA documentation by topic or keyword. [Method and job reference](ORCA_METHODS.md) · [CLI execution](CLI.en.md)

![Calculation settings alongside the editable ORCA input preview](images/input-preview.png)

## Analyze results

When opening an ORCA output, the status bar shows the current reading or analysis stage and progress. **Cancel opening** releases the window immediately so another file can open while the cancelled worker exits.

Select a numbered optimization step in the curve or the energy table to see its RMS and maximum gradients and displacements. The adjacent table shows the printed values, thresholds, decisions and source line numbers. The dialog initially selects the latest step with criteria. The separate final energy evaluation and older projects without criteria show an empty-state message.

### Geometries, properties and reaction paths

For a usable optimization or transition-state optimization log, the imported structure uses the latest usable optimization or final geometry. An unconverged or interrupted job can still supply a usable partial frame. Check the termination and convergence evidence. For an ordinary multi-frame XYZ, the trajectory player starts at frame 1. Drag its slider, type a frame number or click **Play** to inspect the series.

The **Calculation results** grid uses short labels such as `G`, `H` and `ZPE`. Hover over a cell for three seconds to see the full name, exact value and available source details. The clipboard uses the full names.

The detail table keeps consistent column positions as you select properties. **Interpretation** explains the physical or chemical meaning of recognized quantities and gives context for reading their values.

Click an item in **Calculation results** to inspect values and their source lines. The Result workspace can show geometry-bound datasets or a report from a separate log. **Optimization curve…** selects the last run initially and shows the final stationary-point evaluation separately when one exists. **IRC path…** and **NEB-TS path…** appear when their corresponding data were parsed. Keep available companion trajectories beside the original log. A point with energy alone can remain in a curve while its geometry and **Use this frame for a new task** are unavailable.

Use **Use this frame for a new task** from a coordinate-bearing frame to open a separate **Input** window with a follow-up calculation. Active projects can carry their current settings. A separate log can supply settings associated with the selected ORCA job. **Continue in Input** lets you choose a job when several are available. Review charge, multiplicity and imported settings. Use **Edit full log input…** to check and retain echoed directives that need native-text editing. Use **Use in design** to adopt a displayed project geometry as an undoable design edit. [ORCA output coverage](ORCA_LOG_COVERAGE.md) · [Frame and curve exports](CLI_RESULTS.md)

### Atomic values and spectra

- Open an atom-resolved dataset to inspect quantities supported by the log, such as Mulliken, Löwdin, Hirshfeld, MBIS or CHELPG values. Open **Atomic populations…** to choose the available dataset and use labels, atom colors or both. Adjust decimal precision, color stops and limits. Save a named scale when several structures must share limits.
- In **Spectra**, select the printed table to inspect IR frequencies and intensities, Raman activities, electronic absorption, circular dichroism or NMR where reported. Choose sticks and/or a curve, a Gaussian, Lorentzian or pseudo-Voigt profile, width and axis options. Note the table, units and broadening settings when exporting a figure.
- NMR can plot one element at a time. For chemical shifts, enter the reference shielding. Printed spin–spin couplings are available separately, as signed values per atom pair in hertz. The 1D preview plots uncoupled sites.
- In **Vibrational modes…**, the latest complete frequency calculation is selected initially when several are present. Choose another group or a specific mode number, including imaginary modes, from the viewer. A frequency row can open its own matching group. Animation requires a matching reference geometry and complete displacement vectors. A log with frequencies alone can still support a mode-position plot. Use the playback, amplitude and speed controls and export a GIF or H.264 MP4. [Spectra and vibration reference](CLI_RESULTS.md)

![A spectrum preview with line-shape and axis controls](images/spectrum-plot.png)

## Inspect orbitals and wavefunctions

Open `Examples/Orbitals/OH.molden.input` to explore a wavefunction, or `Examples/Orbitals/water-homo.cube` to explore a scalar grid. Supported real-valued ORCA 6.1.1 files include GBW, QRO, UNO, UNSO, UCO and supported localized or correlated natural sets. When prompted, use the built-in converter, choose a compatible `orca_2mkl` executable or open an existing matching Molden conversion. Save the conversion beside the relevant job files if you need it for later inspection.

- Choose the spin and orbital or the appropriate Cube field. ORCA orbital numbering starts at zero within a spin channel. Occupations and energy values depend on the selected orbital set. Use the isovalue, surface quality, phase colors and camera controls to compare views. Keep the same isovalue and colors when comparing orbitals across calculations.
- Click **Orbital decomposition** to group contributions by atom, angular momentum or both where the selected method supports it. Methods include Mulliken, Löwdin, SCPA, Stout–Politzer, Bickelhaupt, NAO and real-space Hirshfeld and Becke. For a Cube, confirm it contains orbital amplitudes before applying real-space orbital decomposition.
- Click **Wavefunction analysis…** to inspect NBOs and atomic populations, compute ELF, LOL, densities and other scalar fields, or color an electron-density surface by electrostatic potential. Select the analysis, set its options and click **Calculate**, then **Export…**. Export grid values as Cube or an ESP surface as PLY. Availability depends on the source data and analysis selected. [Orbital sets, methods and numerical checks](ORBITALS.md)

## Export, customize and update

- **File → Export structure image…** uses the active workspace. Choose the desired sketch or 3D view, size, fit, colors, labels and background. Structure and spectrum images support PNG, JPEG, BMP and PDF. Use the spectrum preview's **Export image…** for plot layout, grid and canvas settings. The CLI also exports numerical data for analysis and reproducible figures.
- **View → Molecular appearance…** controls the model, element colors, sizes and display distance used for inferred bonds. Change the model or label visibility without changing Cartesian coordinates. Import one extracted JSON from the `colors` folder of a color extension, then save it. Select **OrcaView default** to restore the original colors. [Color installation](extensions/install-color.md)
- **View → Interface language…** selects built-in English or a language extension. Extract the entire language pack, choose the extracted `languages` folder, select Simplified Chinese, Traditional Chinese, German or Japanese, save, and restart. Keep the folder available or select its new location after moving it. [Language installation](extensions/install-language.md)
- **Help → Check for Updates…** finds releases in the current update channel. Save work before choosing an in-place update. Keep projects and customized examples out of the Windows and Linux program folder or the macOS application bundle. Upgrade macOS a55 or earlier manually from the new DMG. Upgrade Windows a42 or earlier by manually extracting the newer single-file package. For a legacy Windows update, open the new version once so it can check and clean up eligible old updater files. Any recovered personal files are placed beside the installation. [Releases and version notes](https://github.com/lightzfpwings/OrcaView/releases)

## Troubleshooting and reproducibility

| Symptom | What to check |
| --- | --- |
| The file opens in a different workspace than expected. | Single-frame XYZ and ORCA results open in **Result**. Multi-frame XYZ opens the player. Valid wavefunctions open in **Orbitals**. Select the workspace explicitly to edit or prepare an input. |
| Exporting `.inp` is disabled. | Look for an empty design, an unsupported combination, inconsistent charge and multiplicity, or invalid pending preview edits. Review the validation message and switch to the native text editor when needed. |
| The log shows no geometry, missing stages or a disabled animation. | Check whether the coordinate block, electronic state and displacement vectors were printed. Verify the correct job, the termination lines and any needed companion trajectory. Use the separate output summary to inspect a partial log. |
| Orbital data are missing after moving a project. | Keep the original Molden, Cube or ORCA binary available. Check the recorded path and that the content matches. Reopen a matching source or rebuild the conversion if needed. |
| A local calculation fails to start or stops early. | Check the executable path, ORCA environment, available cores and memory, staged `job.inp` or native deck and output in the attempt directory. |
| An image export fails or the desktop will not open over SSH. | Use a terminal on the host to check the error. Use the CLI for data and set `ORCAVIEW_HEADLESS=1` for non-interactive work. Offscreen image export still requires the Qt rendering dependencies and system libraries. |
| The language or a palette does not appear. | Confirm that the extension ZIP was fully extracted. For language use the `languages` folder and restart after saving. For color select a JSON file, then save the appearance settings. |

For a reproducible analysis, save the source structure, exact ORCA input and companions, log, OrcaView project, and numerical tables before editing or exporting figures. Record the OrcaView and ORCA versions, job or frame, source lines, analysis method, units and plotting parameters. Use the examples in a writable location when learning a workflow. See the [command-line manual](CLI.en.md) for scripted runs, data export and exact commands alongside the desktop workflow.
