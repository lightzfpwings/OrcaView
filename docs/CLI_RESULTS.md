# Results and spectra from the command line

Use `orcaview results FILE` for a JSON inventory of geometry revisions, frames, datasets, property series and spectrum tables. The input may be an OrcaView project, an ORCA output or a supported structure file. Source line numbers and entry numbers start at one. Entry numbers work across repeated imports of the same log. Projects also retain the stable geometry and dataset IDs.

```sh
orcaview results Examples/water-sp.out
orcaview results Examples/water-sp.out --dataset mulliken-charge --format csv -o charges.csv
orcaview results Examples/hydroxyl-populations.out --dataset mulliken-spin --format csv -o spin.csv
orcaview results Examples/hydroxyl-populations.out --dataset mbis-electrons --format csv -o populations.csv
orcaview render Examples/hydroxyl-populations.out spin.png --population mulliken-spin --population-scale bwr --population-symmetric --labels --rotate y:75
orcaview results Examples/water-sp.out --property "Final single-point energy" --format tsv
orcaview results work.oview.json --geometry 2 --format csv -o frame.csv
orcaview results work.oview.json --evidence -o sources.json
orcaview results work.oview.json --all -o full-results.json
```

Select a geometry by its entry number, snapshot ID or frame ID. Select a dataset by number, persisted ID or unique kind. A per-atom CSV uses the coordinates and stable atom identities of the dataset's own frame. The status column distinguishes missing values, atoms outside its axis, and externally stored values. JSON retains shape, axis identities, units, quality notes, source records and the external array reference. The raw log remains separate from geometry-bound results. Use `--properties` for every parsed observation with its context, unit and original line, or select an individual series with `--property`.

## Optimization, IRC, NEB-TS and vibrational modes

Open an ORCA OPT or OptTS output and select **Result → Optimization curve…**. The chart preserves the printed cycle numbers and energy increases. Switch between absolute energy in Eh and the change from the first point in mEh. Click to select the printed cycle, energy and source line. Double-click a curve marker or an energy value in the table to inspect its structure in the adjacent preview. A diamond marks the separate stationary-point evaluation and opens its own coordinates. Compound outputs have a calculation selector. If a point has no usable Cartesian coordinates, the preview reports the missing frame. Saving the result as an OrcaView project retains the recorded frames for reopening.

Open or drop any file containing multiple XYZ frames, including extended XYZ and ORCA's `>`-separated `.allxyz` layout. OrcaView reads the frames from the contents. The slider and frame number move between the original frames, and **Play** displays them in file order. A file with one frame opens as a molecular structure. To open a trajectory from a terminal, run the command below.

```sh
orcaview gui "water trajectory"
```

Open an ORCA IRC `.out` or `.log` file and select **Result → IRC path…**. The horizontal axis shows signed path steps. Zero marks the transition state when identified by ORCA, or the starting structure for a downhill run. Energies are shown in Eh. Double-click a point or a table energy to inspect its structure. Keep the ORCA trajectory files in the same directory as the log to include the Cartesian coordinates for each step. The complete trajectory (`*_IRC_Full_trj.xyz`) and individual forward, backward and downhill trajectories (`*_IRC_F_trj.xyz`, `*_IRC_B_trj.xyz`, `*_IRC_D_trj.xyz`) also open directly in the trajectory player. The log can display an energy curve when some coordinate files are missing. Projects saved with IRC frames retain those coordinates when reopened. [ORCA IRC tutorial](https://www.faccts.de/docs/orca/6.1/tutorials/react/irc.html)

Open a NEB-TS `.out` or `.log` and select **Result → NEB-TS path…**. The final summary shows the band images, the climbing image, and the separately refined transition state when ORCA reports it. Double-click a curve point or table row to inspect its structure. The main log can also load iterations from its companion `*.NEB.log` in the same directory. Opening that companion log directly shows its recorded iterations. Keep the matching `*_MEP_ALL_trj.xyz` and `*_MEP_trj.xyz` or `*_MEP.allxyz` nearby to inspect their image coordinates. ORCA can write coordinates for an earlier iteration than the final summary. Each curve uses coordinates supported by its own source data. The **Optimization curve…** viewer shows the subsequent TS refinement cycles and can use the associated `*_trj.xyz` for coordinates omitted from the log. [ORCA NEB output formats](https://www.faccts.de/docs/orca/6.1/manual/contents/structurereactivity/neb.html)

The trajectory player directly opens optimization `*_trj.xyz`, IRC trajectories and NEB initial, MEP, history and `.allxyz` files. Select a frame with the slider or play the original sequence. When an energy is present in its XYZ comment it appears with the structure.

In the trajectory player or a structure preview beside an energy curve, choose **Use this frame for a new task**. The selected coordinates open in a separate calculation window. For a trajectory or an active result project the new window carries the current editable calculation settings. A frame from a separate ORCA report uses the settings for its recorded job when available. The source window remains available for selecting more frames.

Opening an XYZ structure or an ORCA `.out` or `.log` selects **Result**. A converged optimization opens at the stationary point. An interrupted optimization opens at the latest step with matching coordinates and energy. Choose **Continue in Input** to load the job’s structure, method, basis, task, electronic state and available resource and block settings. For a compound log, select the job to continue.

When the source contains directives outside the form, **Edit full log input…** opens the native deck with the current coordinates. The preview and `.inp` export retain the full deck for a simple XYZ geometry, including changes to the process count and memory. Changing the calculation in the form generates a new input from the form settings.

**Result → Vibrational modes…** plays the Cartesian displacements printed under `NORMAL MODES` on their reference geometry. When an output contains several frequency calculations, the viewer opens on the last group with usable vectors and matching coordinates. Use the calculation selector to revisit earlier groups. Select a mode by its ORCA number and frequency in cm⁻¹. Imaginary frequencies retain their sign. The amplitude sets the peak excursion of the most mobile atom in Å, and playback speed controls the display tempo. Use **Equilibrium** to pause on the reference geometry. A frequency list or IR table alone can be inspected as a table. Projects saved with vectors retain them when the original log moves. To add vectors to an older project, reopen the original output.

The initial 3D view chooses among +X, +Y, +Z and the first two octant bisectors, in the on-screen triad's frame. It favors views with less projected atom overlap. Choose **X**, **Y** or **Z** to look from the corresponding positive axis while preserving zoom and pan. The main window and vibration viewer also provide six incremental rotation buttons. The angle starts at 15° and accepts 0–360°. Hover over a numeric field to see its allowed range. Left-drag to rotate, right-drag to pan and scroll to zoom. **Reset view** restores the initial orientation, zoom and centering. In the vibration viewer, **Restore defaults** also resets the rotation increment, peak amplitude (0.35 Å) and speed (one cycle per second). Both controls keep the selected mode.

Choose **Export animation…** and select **Animated GIF** or **MP4 video**. Both use the current camera, molecular appearance, amplitude and speed. The GIF loops one cycle indefinitely. The MP4 plays three cycles in H.264. The molecular drawing is rendered on white at 25 frames per second, with the current view's proportions and 1280 pixels on its longer side.

The desktop packages include `Examples/water-opt-freq.out` for both views. To export an animation from a terminal, supply the printed ORCA mode number. With several frequency calculations, the command defaults to the last group with matching geometry and usable vectors. Use `--group` with the one-based number in the results inventory to select a different group.

```sh
orcaview results Examples/water-opt-freq.out --optimization --format csv -o energies.csv
orcaview results Examples/water-opt-freq.out --normal-modes --format tsv -o modes.tsv
orcaview vibration Examples/water-opt-freq.out water-bend.gif --mode 6 --rotate y:30
orcaview vibration Examples/water-opt-freq.out water-bend.mp4 --mode 6 --rotate y:30
```

The energy table uses one row per printed evaluation and labels the final evaluation `final`. The mode table uses one row per atom and mode, with the equilibrium coordinates in Å, the original ORCA vector components and their source lines. JSON preserves the grouping by calculation.

## Spectra

Running `orcaview spectrum FILE` lists the available tables, including their kind, title, row count and source line. Use their entry numbers if a log contains multiple tables of the same kind. The table number is optional for a file with a single spectrum when an explicit format is selected.

```sh
orcaview spectrum Examples/water-raman.out
orcaview spectrum Examples/water-raman.out --table ir --format table -o ir-lines.csv
orcaview spectrum Examples/water-nmr.out --table 1 -o nmr.csv
orcaview spectrum Examples/water-nmr.out --table 1 --element H -o h-shielding.png
orcaview spectrum Examples/water-nmr.out --table 1 --element H --reference-ppm 32.115 --format sticks -o h-shifts.csv
orcaview spectrum Examples/water-nmr.out --table 2 -o hh-coupling.png
orcaview spectrum Examples/peroxide-uv-cd.out --table 1 --format sticks --unit eV -o sticks.csv
orcaview spectrum Examples/water-raman.out --table ir --format curve --fwhm 18 --normalize -o ir-curve.csv
orcaview spectrum Examples/water-raman.out --table ir --format png --shape pseudo-voigt \
  --mix 0.4 --range 1300 3900 --layers both --color '#214477' --stroke-width 2.5 -o ir.png
```

| Format | Output |
| --- | --- |
| `table` | All printed table columns and rows as CSV. Supports frequency lists, NMR shieldings and couplings as well as IR, Raman and optical spectra. |
| `sticks` | Positions and signed strengths as CSV. For NMR shielding, the second column counts nuclei at each position. |
| `curve` | Sampled and broadened curve as CSV. |
| `png`, `jpg`, `jpeg`, `bmp`, `pdf` | The desktop figure, drawn offscreen. The output filename extension selects the format. The default is 1800 × 1100 pixels. PDF retains vector geometry. |

IR, Raman, UV–visible, CD and NMR shielding tables support sticks, curves and PNG. Optical axes accept `nm`, `eV` or `cm-1`. The vibrational unit is `cm-1`. FWHM uses the active axis unit. Adjust the shape with `--shape gaussian|lorentzian|pseudo-voigt`, the pseudo-Voigt Lorentzian fraction with `--mix 0…1`, and the sampling grid with `--points`. Narrow peaks gain extra local samples where needed. `--normalize` scales the curve by the largest absolute value in the selected range.

NMR plots show one element at a time. The default is H when present. Each printed site contributes one count, summed at identical positions. By default the figure shows absolute shielding σ in ppm with 0.05 ppm Lorentzian broadening. Supply `--reference-ppm` to plot δ = σref − σ on a decreasing axis. Use a reference for the same element and calculation method. The 32.115 ppm example uses TMS calculated with HF/def2-SVP. The curve represents uncoupled sites. A J table exports directly to a signed chart in Hz with `--format png` or to the original pairs with `--format table`. [ORCA NMR manual](https://www.faccts.de/docs/orca/6.1/manual/contents/spectroscopyproperties/nmr.html)

The plots accept `--layers both|curve|sticks`, `--grid` or `--no-grid`, `--reverse` or `--no-reverse`, `--color '#RRGGBB'` and `--stroke-width` from 0.5 to 6. The direction defaults to decreasing wavenumber for IR. The raw stick CSV retains the printed intensities with every appearance setting.

JSON and CSV/TSV commands run without Qt. PNG export requires the optional Qt offscreen renderer. Successful file exports are quiet. Commands report invalid input or a failed export on standard error with a nonzero exit status.


## Compound jobs, frames and reaction paths

Use `results FILE --jobs` to list echoed input settings and printed job labels. Pass the displayed label, such as `--log-job "Job 2"`, to restrict property series, spectra and reaction paths. File-level termination status and source line numbers refer to the original log. The main input of a compound calculation may have its own entry.

`--frames` lists XYZ frames in file order. For an ORCA result it lists coordinate-bearing optimization evaluations, IRC steps and NEB images, including verified frames from companion files. Frame numbers start at one and remain stable when filtering by job. An energy point without coordinates still appears in its curve. Select it in the path data to see its energy and evidence. Select a numbered frame with `--frame N` to obtain coordinates or use it with the project, preview and render commands. A saved geometry revision can also be exported with `--geometry N --format xyz`.

```sh
orcaview results compound.out --jobs
orcaview results compound.out --log-job "Job 2" --properties --format csv -o job2.csv
orcaview results reaction.out --irc --format csv -o irc.csv
orcaview results band.NEB.log --neb -o paths.json
orcaview results trajectory.allxyz --frames
orcaview results reaction.out --frames --format csv -o frames.csv
orcaview results reaction.out --frame 3 --format xyz -o step.xyz
orcaview curve optimization.out energies.pdf --kind optimization --relative --point 2
orcaview curve band.NEB.log iteration.png --kind neb --run 2 --no-relative
```

`curve` draws the desktop optimization, IRC and NEB plots. Choose a run when the report contains several. A selected point is a one-based row in the curve table. Optimization uses Eh or relative mEh. NEB uses relative kcal/mol or absolute Eh. IRC uses absolute Eh and signed path steps. The image accepts `--width`, `--height`, `--scale` and a PNG, JPG, BMP or PDF output filename.

## Spectrum image layout

Select the desktop plot aspect ratio with `--ratio original|1:1|4:3|16:9`. `--scale` takes a whole number from 1 to 8. `--canvas-width` and `--canvas-height` center the scaled plot with padding or cropping. Use `--transparent` for PNG or PDF. A frequency table without intensities can export a mode-position plot.

```sh
orcaview spectrum water.out --table ir --ratio 16:9 --scale 2 --transparent -o infrared.pdf
orcaview spectrum compound.out --log-job "Job 2" --table 1 -o spectrum.png
```

## Orbital inventory, composition and rendering

`wavefunction convert INPUT [-o OUTPUT]` explicitly converts a supported ORCA orbital binary to a validated Molden file. Omit the output to use the normal sidecar filename. Pass `--converter` for an installed `orca_2mkl` and `--replace` to permit replacement of an existing regular Molden file.

`wavefunction orbitals` lists ORCA's zero-based orbital numbers within each spin, occupations, energies when available, and canonical HOMO/LUMO labels. For a Cube it lists field identifiers and value ranges. Linked files reopened through a project use the recorded content digest.

```sh
orcaview wavefunction orbitals OH.molden.input --spin beta --format csv
orcaview wavefunction orbitals OH.molden.input --orbital-set natural
orcaview wavefunction composition OH.molden.input --orbital HOMO --spin beta --method lowdin --group-by both
orcaview wavefunction composition water-homo.cube --field-id 4 --amplitude --method becke
orcaview wavefunction render OH.molden.input beta.png --orbital HOMO --spin beta --surface-quality fine --rotate y:20
orcaview wavefunction render formaldehyde.molden.input bond.pdf --nbo 3
orcaview wavefunction render formaldehyde.molden.input potential.png --surface-esp --isovalue .001 --color-limit .05
orcaview gui OH.molden.input --workspace orbitals --spin beta --orbital HOMO --isovalue .05 --screenshot panel.png
```

Coefficient-based decompositions include Mulliken, Löwdin, SCPA, Stout–Politzer, Bickelhaupt and NAO. Group percentages by `atom`, `angular` or `both`. Becke and Hirshfeld partition in real space by atom. Cube grids require explicit `--amplitude` confirmation for an orbital decomposition. Density-derived natural orbitals require a complete density orbital set. An exported scalar Cube from `wavefunction field` can be passed to `wavefunction render`. For an ESP-colored surface use `--surface-esp`. The grid spacing, padding, density isovalue and potential scale match the standalone PLY calculation.

Surface exports support the desktop's quality presets, phase-pair names or two custom hex colors, camera orientation, zoom, pan, model appearance, canvas size, scaling and transparent PNG/PDF. The same orbital, spin, field, quality and phase selections can initialize the Orbitals workspace.
