"""Inspect MO and Cube inventories, quantify contributions and select orbital surfaces."""

import csv
from io import StringIO
import json
from pathlib import Path

from orcaview.cli_io import write_text
from orcaview.io.cube import CubeData
from orcaview.results.field_catalog import METHODS, SPACE_METHODS


def _selection(options):
    options.add_argument("--orbital-set", choices=("file", "natural"))
    options.add_argument("--spin", choices=("alpha", "beta"))
    choose = options.add_mutually_exclusive_group()
    choose.add_argument("--orbital", help="ORCA orbital number within spin (zero-based), HOMO or LUMO")
    choose.add_argument("--field-id", type=int, help="Printed Gaussian Cube field identifier")


def add_view_options(options):
    _selection(options)
    options.add_argument("--isovalue", type=float, help="Positive absolute value used for signed surfaces")
    options.add_argument("--surface-quality", choices=("coarse", "standard", "smooth", "fine"))
    color = options.add_mutually_exclusive_group()
    color.add_argument("--phase-colors", nargs=2, metavar=("POSITIVE", "NEGATIVE"), help="Hex phase colors")
    color.add_argument("--phase-palette", help='Named phase pair such as "Green / purple"')


def register(commands):
    inventory = commands.add_parser("orbitals", help="List original or density-derived orbitals, or Cube fields")
    composition = commands.add_parser("composition", help="Print percentage contributions to an orbital or Cube amplitude")
    for cmd in (inventory, composition):
        cmd.add_argument("input", type=Path)
        cmd.add_argument("-o", "--output", type=Path)
        cmd.add_argument("--format", choices=("json", "csv"), default="json")
        _selection(cmd)
        cmd.set_defaults(handler=tabulate)
    composition.add_argument("--method", choices=METHODS)
    composition.add_argument("--group-by", choices=("atom", "angular", "both"), default="atom")
    composition.add_argument("--amplitude", action="store_true", help="Confirm the Cube field contains an orbital amplitude")

    render = commands.add_parser("render", help="Export an orbital or Cube isosurface to PNG, JPG, BMP or vector PDF")
    render.add_argument("input", type=Path)
    render.add_argument("output", type=Path)
    analysis = render.add_mutually_exclusive_group()
    analysis.add_argument("--nbo", type=int, help="One-based bond orbital number from wavefunction nbo")
    analysis.add_argument("--surface-esp", action="store_true", help="Render ESP-colored electron density")
    render.add_argument("--threshold", type=float, help="NBO full occupancy fraction")
    render.add_argument("--spacing", type=float, help="ESP grid spacing in angstroms")
    render.add_argument("--padding", type=float, help="ESP grid margin in angstroms")
    render.add_argument("--color-limit", type=float, help="Symmetric ESP color limit in Eh/e")
    add_view_options(render)
    from orcaview.cli_render import _view_options
    _view_options(render)
    render.add_argument("--width", type=int, default=800)
    render.add_argument("--height", type=int, default=600)
    render.add_argument("--scale", type=int, choices=range(1, 9), default=1)
    render.add_argument("--canvas-width", type=int)
    render.add_argument("--canvas-height", type=int)
    render.add_argument("--transparent", action="store_true")
    render.set_defaults(handler=export_image)


def selected_indices(wave, args):
    if isinstance(wave, CubeData):
        if args.spin or args.orbital or args.orbital_set:
            raise ValueError("Use --field-id for a Cube.")
        indices = [i for i, f in enumerate(wave.fields) if args.field_id is None or f.identifier == args.field_id]
    else:
        if args.field_id is not None:
            raise ValueError("--field-id requires a Cube.")
        frontiers = wave.frontiers()
        spin = args.spin.capitalize() if args.spin else None
        pick = args.orbital.upper() if args.orbital is not None else None
        indices = [i for i, mo in enumerate(wave.orbitals) if (spin is None or mo.spin == spin)
                   and (pick is None or pick == str(mo.number) or (pick in ("HOMO", "LUMO") and pick == frontiers.get(i)))]
    if not indices:
        raise ValueError("No matching orbital or Cube field. Use wavefunction orbitals to list its identifiers.")
    return indices


def _composition(wave, index, engine, args):
    import numpy as np
    from orcaview.results.orbital_analysis import CubeOrbitalAnalysis

    cube = isinstance(wave, CubeData)
    method = args.method or ("becke" if cube else "mulliken")
    if cube:
        if not args.amplitude:
            raise ValueError("Confirm this Cube contains an orbital amplitude with --amplitude.")
        if wave.field_spec:
            raise ValueError("This Cube declares a scalar analysis field rather than an orbital amplitude.")
        engine = CubeOrbitalAnalysis(wave)
    elif args.amplitude:
        raise ValueError("--amplitude confirms a Cube field.")
    if method in SPACE_METHODS and args.group_by != "atom":
        raise ValueError("Real-space methods provide atom contributions.")
    item = wave.fields[index] if cube else wave.orbitals[index]
    result = engine.composition(item, method)
    values = result.percentages
    rows = []
    if args.group_by == "atom":
        rows = [dict(atom=i, element=a.element, percent=float(v)) for i, (a, v) in
                enumerate(zip(wave.molecule.atoms, values.sum(axis=1)), 1)]
    elif args.group_by == "angular":
        rows = [dict(shell="spdfgh"[l], percent=float(values[:, l].sum())) for l in sorted(set(engine.angular))]
    else:
        rows = [dict(atom=int(i)+1, element=wave.molecule.atoms[i].element, shell="spdfgh"[l], percent=float(values[i,l]))
                for i, l in sorted(set(zip(engine.atoms, engine.angular)))]
    meta = dict(method=method, group_by=args.group_by, norm=result.norm, total_percent=float(np.sum(values)))
    meta.update({"field_id": item.identifier} if cube else {"number":item.number, "spin":item.spin, "kind":wave.kind})
    return rows, meta


def tabulate(args):
    from orcaview.cli_wavefunction import orbital_input
    _, wave = orbital_input(args.input, args.output)
    cube = isinstance(wave, CubeData)
    engine = None
    if args.orbital_set == "natural" or (args.analysis == "composition" and not cube):
        if cube:
            raise ValueError("A Cube has no orbital coefficient set.")
        try:
            from orcaview.results.orbital_analysis import OrbitalAnalysis
        except ModuleNotFoundError as exc:
            if exc.name != "numpy":
                raise
            raise ValueError("Orbital analysis requires NumPy.") from exc
        engine = OrbitalAnalysis(wave)
        if args.orbital_set == "natural":
            wave = engine.natural_orbitals()
    indices = selected_indices(wave, args)
    if args.analysis == "composition":
        if len(indices) != 1:
            raise ValueError("Select one entry with --orbital and --spin, or --field-id.")
        rows, meta = _composition(wave, indices[0], engine, args)
    elif cube:
        rows = [dict(identifier=wave.fields[i].identifier, minimum=wave.fields[i].minimum, maximum=wave.fields[i].maximum)
                for i in indices]
        meta = {"kind":"cube", "grid_shape":wave.grid.shape, "comments":wave.comments}
    else:
        frontier = wave.frontiers()
        rows = [dict(number=wave.orbitals[i].number, spin=wave.orbitals[i].spin, energy_Eh=wave.orbitals[i].energy,
                     occupation=wave.orbitals[i].occupation, symmetry=wave.orbitals[i].symmetry, frontier=frontier.get(i))
                for i in indices]
        meta = {"kind":wave.kind, "complete_density":wave.complete_density}
    if args.format == "csv":
        stream = StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        text = stream.getvalue()
    else:
        text = json.dumps({**meta, "rows":rows}, indent=2, allow_nan=False) + "\n"
    write_text(args.output, text)
    return 0


def export_image(args):
    from orcaview.cli_io import check_output
    from orcaview.cli_render import run_offscreen
    check_output(args.input, args.output)
    return run_offscreen("orbital", args)
