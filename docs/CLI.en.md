# OrcaView command-line manual

[简体中文](CLI.md) · [Desktop manual](MANUAL.en.md) · [CLI coverage](CLI_COVERAGE.md)

This reference applies to OrcaView 0.1.0a99 and 0.1.0b1.

## Start OrcaView from a terminal

| Installation | Example |
| --- | --- |
| Python installation | `orcaview --help` or `python -m orcaview --help` |
| macOS on Apple Silicon | `/Applications/OrcaView.app/Contents/MacOS/OrcaView --help` |
| Linux x86-64 portable | Run `./OrcaView --help` inside the extracted folder. |
| Windows x64 portable | Run `& '.\OrcaView.exe' --help \| Out-Host` in PowerShell inside the extracted folder. |

Each subcommand offers its own `--help`, including nested commands such as `wavefunction render --help`. Replace `orcaview` in the examples with the appropriate launcher. Paths beginning with `Examples/` refer to the examples bundled with the desktop app. Work in a writable folder and quote paths that contain spaces. In interactive PowerShell, pipe the portable launcher's output to `Out-Host` or `ConvertFrom-Json` so PowerShell waits for the process. A script can also launch it as a subprocess, wait and capture stdout, stderr and the exit status.

The source install provides the parser and data workflow with `python -m pip install .`. Install `".[gui]"` for Qt rendering, NumPy wavefunction analysis, Open Babel geometry tools and video encoding. Some non-XYZ formats require Open Babel even when running without a display. A local calculation needs a separately installed ORCA executable. The workspace targets ORCA 6.1.1.

## Command reference

| Command | Purpose and main options |
| --- | --- |
| `manual [QUERY]` | Locate an indexed ORCA manual section and PDF page, for example `manual MaxIter`. |
| `methods [METHOD]` | List method families or inspect valid settings for a method and job. Add `--blocks` to list advanced fields. |
| `resources` | Report detected CPU and RAM limits, fixed new-job targets and recommendations as JSON. |
| `project INPUT -o OUTPUT` | Import structures and logs, edit calculation settings, save a project or export XYZ. Use `--new empty\|carbon\|water` or `--demo m1\|m6` to start from built-in data. |
| `migrate SOURCE DESTINATION` | Write a migrated schema-1 project as a separate file. |
| `preview [INPUT] [-o FILE]` | Generate an ORCA deck from a structure or project. With no input, use built-in water. |
| `native-input [INPUT] [-o FILE]` | Read or write an independent ORCA input verbatim, or recover an echoed deck with `--from-log`. |
| `run INPUT --orca FILE --workdir DIR` | Freeze and run structured or native input. Add `--timeout SECONDS` to set a time limit. |
| `attempts DIR` | Inspect persisted attempts, select `--id ID`, list `--artifacts`, or request `--cancel ID`. |
| `pdb search\|info\|download` | Search the public RCSB archive, inspect metadata and save deposited PDB or PDBx/mmCIF coordinates. |
| `design [INPUT]` | Inspect or edit a geometry using `--apply JSON` or `--script FILE`, then optionally save with `-o PROJECT`. |
| `fragment export\|import` | Move one bonded component between structures using a fragment JSON file or a pipe. |
| `inspect OUTPUT` | Print a single-job ORCA summary. For the full compound report use `results`. |
| `results INPUT` | List or export jobs, properties, geometries, datasets, frames, paths, normal modes and source evidence. |
| `curve INPUT IMAGE --kind KIND` | Draw an optimization, IRC or NEB energy curve. |
| `spectrum INPUT` | List spectra or export a table, sticks, a broadened curve or a figure. |
| `render INPUT IMAGE` | Export a structure, 2D sketch, polymer ribbon or cartoon, or an atomic population figure. |
| `vibration INPUT MOVIE --mode NUMBER` | Export a printed normal mode as GIF or H.264 MP4. |
| `wavefunction ACTION` | Convert, list, analyze or render orbitals and atomic populations, fields and surfaces. |
| `settings appearance\|language` | Query or set shared desktop and CLI preferences. |
| `gui [INPUT]` | Open a workspace or write an offscreen screenshot. Set the workspace, selection, camera, panels or orbital before opening. |
| `update ACTION` | Check, download or install a verified official release. |

## Prepare and run a calculation

```sh
orcaview resources
orcaview methods B3LYP --job OPT --blocks
orcaview project Examples/water.xyz --method B3LYP --basis def2-SVP --job OPT --cores 4 -o water.oview.json
orcaview preview water.oview.json -o water.inp
orcaview run water.oview.json --orca /absolute/path/to/orca --workdir attempts --timeout 3600
orcaview attempts attempts
```

The default target for a new calculation is 16 processes and 4096 MB per ORCA process. `resources` gives a separate recommendation for the current host. Existing projects keep their stored settings. Use `--cores` and `--maxcore` to set explicit values. For parallel execution, configure ORCA's parallel environment on the host. Pass the absolute ORCA path, for example `C:\ORCA\orca.exe` on Windows.

Use `--frame N` to start from a numbered XYZ or ORCA result frame, or `--log-job SELECTOR` to continue one job in a compound output. These choices are mutually exclusive for a given command. The source format can override the filename extension when identifying an XYZ trajectory. The `preview`, `project` and `run` commands share calculation parameters such as `--charge`, `--multiplicity`, `--method`, `--basis`, `--job`, `--solvation`, `--opt-convergence` and repeated `--set Block.Key=value`. Use `--edit-input FILE` or `--edit-input -` to normalize an edited structured deck with an inline `* xyz` block before applying explicit flags. `--reset-calculation` starts from defaults and `--clear-blocks` clears existing advanced overrides. [Method catalog and job coverage](ORCA_METHODS.md)

Each run stages its input and files in a separate attempt directory. Use `attempts DIR --id ID --artifacts` to inspect that attempt. Run `attempts DIR --cancel ID` in another terminal to request cancellation of a live CLI attempt under the same directory. Ctrl+C can also cancel the foreground run.

```sh
orcaview native-input compound.out --from-log --log-job 2 -o recovered.inp
orcaview run recovered.inp --native --orca /absolute/path/to/orca --workdir attempts
```

For an independent single-job native input, `native-input` preserves UTF-8 BOM and line endings. Pass `-` as the input or output for a pipeline. `run --native` freezes the deck without rewriting it. Stage dependencies such as a coordinate or GBW file with repeated `--companion FILE`. A staged companion uses its basename inside the attempt directory. In native mode `--cores` and `--maxcore` enforce a budget without editing the deck. For dynamic Compound programs, native decks containing several jobs, or external includes, run the deck directly with ORCA.

## Design structures and set the camera

```sh
orcaview design Examples/water.xyz --apply '{"op":"set-bond-length","atom_ids":[1,2],"target":1.02}' -o edited.oview.json
orcaview fragment export edited.oview.json water.fragment.json --atoms 1
orcaview fragment import water.fragment.json dimer.oview.json --into edited.oview.json
orcaview design --apply '{"op":"generate-biopolymer","polymer":"dna","value":"ACGT"}' -o duplex.oview.json
orcaview render duplex.oview.json duplex.png --view cartoon --view-along x --rotate y:25
```

For longer edits, provide an array of operations in `--script FILE`, or send it through `--script -`. Design steps cover atom and bond editing, rings, fragment transforms, measurements, symmetry, revision selection, hydrogen addition, 2D layout and force-field optimization. The report contains geometry and operation results. Atom rows begin at 1. Stable atom IDs survive in a saved project. PDB ID retrieval requires network access. A standard sequence can build a peptide or complementary DNA duplex offline. [Design operations and JSON fields](CLI_DESIGN.md#operations)

`render` supports `3d`, `2d`, `ribbon` and `cartoon`. Use `--view-along x|y|z`, repeated `--rotate AXIS:DEGREES`, `--zoom` and `--pan X Y` to set a reproducible camera. An output filename chooses PNG, JPEG, BMP or PDF. `--width`, `--height`, `--scale`, `--canvas-width` and `--canvas-height` control the export size. Use `--transparent` with PNG or PDF. For the standalone structure's saved geometry, use `--snapshot`, `--frame` or `--log-job` as appropriate.

Launch an interactive view with `gui INPUT --workspace design` or capture it with `gui INPUT --workspace design --screenshot design.png`. The left polymer view can be set by `--polymer-style`, `--left-zoom` and `--left-pan`. It uses the right pane's orientation and a separate framing. Dragging, picking, playing a trajectory and using dialogs are desktop interactions. In batch jobs use frame numbers, atom IDs, camera options and file exports. [Coverage by desktop workflow](CLI_COVERAGE.md)

## Open RDKit files and retrieve public structures

```sh
orcaview project molecule.rdkit --rdkit-record 2 --no-optimize-3d -o original.oview.json
orcaview project molecule.rdkit --rdkit-record 2 --optimize-3d -o optimized.oview.json
orcaview pdb search "DNA dodecamer" --dna --limit 6
orcaview pdb info 1BNA
orcaview pdb download 1BNA --dna --format mmcif -o 1bna.mmcif
```

Use an RDKit JSON or CommonChem exchange file. A plain JSON filename is accepted when its content contains the format header. Omitting `--rdkit-record` selects molecule 1 in batch commands. A supplied conformer is used by default. `--optimize-3d` applies Open Babel to suitable structures and records the force field in the project. These flags also work with `preview`, `run`, `design`, `render` and `gui`. The standalone batch commands do not prompt. [RDKit JSON formats](https://www.rdkit.org/docs/RDKit_Book.html#json-support)

`pdb search --dna` can browse DNA entries without a keyword. Downloads preserve the archive bytes and report the path, accession, source URL and SHA-256 as JSON. `--dna` on a download requires deposited DNA in the entry. Use `--replace` to replace an existing coordinate file. A downloaded entry can contain other chains, ligands and solvent. [RCSB archive files](https://www.rcsb.org/docs/programmatic-access/file-download-services)

On Windows, `settings file-associations` reports registration. Use `--register` to add OrcaView to the possible handlers and `--open-settings` to open the system settings for the final default choice.

## Inspect results and export figures

```sh
orcaview results Examples/water-opt-freq.out --frames
orcaview results Examples/water-opt-freq.out --frame 1 --format xyz -o frame.xyz
orcaview results Examples/water-opt-freq.out --optimization --format csv -o energy.csv
orcaview curve Examples/water-opt-freq.out opt.pdf --kind optimization --relative
orcaview vibration Examples/water-opt-freq.out bend.gif --mode 6 --rotate y:30
orcaview spectrum Examples/water-raman.out --table ir --format curve --fwhm 18 -o ir.csv
orcaview spectrum Examples/water-raman.out --table ir --format pdf -o ir.pdf
orcaview render Examples/hydroxyl-populations.out spin.png --population mulliken-spin --population-mode both --population-symmetric
```

`results` provides an inventory by default. Use `--jobs`, `--frames` and `--log-job` when there are several jobs or frames. Select a geometry or dataset by number or stable ID, or inspect `--properties`, `--property`, `--irc`, `--neb`, `--normal-modes`, `--evidence` or `--all`. JSON retains units, source evidence and IDs. CSV, TSV and XYZ apply to supported selectors. Keep IRC, NEB and optimization companion trajectories next to the log to recover frames from those files.

`curve` accepts `--run` for a numbered run and `--point` to highlight a row. `vibration` requires the ORCA mode number and defaults to the last usable normal-mode group. Use `--group N` for an earlier group and `--amplitude` or `--speed` to change playback. An output needs usable vectors and their matching geometry to make an animation.

With `spectrum`, select each table by its number or unique kind. Formats are `table`, `sticks`, `curve`, `png`, `jpg`, `jpeg`, `bmp` and `pdf`. Use `--unit`, `--shape`, `--fwhm`, `--range`, `--layers`, `--grid`, `--reverse` and layout options as needed. For NMR shielding select an element with `--element` and supply `--reference-ppm` to report shifts from that reference. [Result selectors and spectrum formats](CLI_RESULTS.md) · [Recognized ORCA log fields](ORCA_LOG_COVERAGE.md)

## Convert and analyze orbital files

```sh
orcaview wavefunction convert job.gbw -o job.molden.input
orcaview wavefunction orbitals Examples/Orbitals/OH.molden.input --spin beta
orcaview wavefunction composition Examples/Orbitals/OH.molden.input --orbital HOMO --spin beta --method lowdin
orcaview wavefunction render Examples/Orbitals/OH.molden.input orbital.png --orbital HOMO --spin beta
orcaview wavefunction field elf Examples/Orbitals/formaldehyde.molden.input -o elf.cube
orcaview wavefunction surface-esp Examples/Orbitals/formaldehyde.molden.input -o esp.ply
orcaview wavefunction populations Examples/Orbitals/OH.molden.input --method npa --format csv -o charges.csv
orcaview wavefunction nbo Examples/Orbitals/formaldehyde.molden.input -o nbo.json
```

Without `-o`, `convert` creates the normal Molden sidecar for a supported ORCA orbital binary. Supply `--converter /path/to/orca_2mkl` to use an installed ORCA converter instead of the built-in converter. A successful conversion validates the new Molden file before placing it at the target. `--replace` explicitly permits replacing an existing regular Molden file. For supported orbital sets, Cube field IDs, spin channels, decomposition methods, density measures and quality options, see the reference. [Orbitals and wavefunction analysis](ORBITALS.md) · [Orbital CLI options](CLI_RESULTS.md#orbital-inventory-composition-and-rendering)

## Set preferences and update

```sh
orcaview settings appearance --model ball-and-stick --atom-scale 1.2
orcaview settings appearance --import-palette /path/to/contrast.json
orcaview settings language --directory /path/to/language-packs --locale zh-Hans
orcaview update check
orcaview update download downloads
```

Extract extension ZIPs before setting a language pack directory or importing a palette JSON. Set `ORCAVIEW_CONFIG_DIR` to a dedicated directory to isolate preferences for an automation or a test. A single export can override appearance without editing persistent settings. [Extension installation](extensions/README.md)

`update check` reports eligibility. `update download DIR` fetches and verifies the package. `update install DIR` installs it into a destination. `update replace-current` updates a packaged installation in place and can return a scheduled status and an error-file path for portable packages. Use `--tag` to query a specific newer official release, and `--archive` with install actions to reuse a local package after verifying it. The updater requires network access to verify official release information.

## Automation and troubleshooting

For data-only work over SSH or in CI, set `ORCAVIEW_HEADLESS=1`. Launching an interactive `gui` in that mode exits without opening a window. Image and animation commands use software offscreen rendering, with the Qt platform libraries and an encoder required where applicable. `ORCAVIEW_RENDER_TIMEOUT` sets the offscreen subprocess time limit in seconds. Its default is 300.

Data commands emit UTF-8 to stdout. Use `-o FILE` where available for data files. Errors go to stderr. Status 0 indicates success, status 2 a rejected command or input, and `run` uses status 1 for a failed attempt and 130 for cancellation. Persisted attempt state has more detail than the exit code.

```sh
export ORCAVIEW_HEADLESS=1
mkdir -p images
for input in ./*.xyz; do
    [ -f "$input" ] || continue
    name=${input##*/}
    orcaview render "$input" "images/${name%.xyz}.png" --model wireframe || exit $?
done
```

```powershell
$orcaview = 'C:\Apps\OrcaView\OrcaView.exe'
$env:ORCAVIEW_HEADLESS = '1'
New-Item -ItemType Directory -Force images | Out-Null
Get-ChildItem -File -Filter '*.xyz' | ForEach-Object {
    & $orcaview render $_.FullName (Join-Path images ($_.BaseName + '.png')) --model wireframe | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "OrcaView failed for $($_.Name)" }
}
```

If an image export reports an unavailable graphics backend, check whether Qt and the platform libraries are available before increasing the time limit. If a result lacks coordinates, inspect the inventory and place any companion trajectories beside the source log. If a run fails, inspect `attempts DIR --id ID --artifacts` and open its captured output.
