"""Local wavefunction analysis commands. NumPy is needed only when executing them."""

from dataclasses import asdict
import csv
from io import StringIO
import json
from pathlib import Path

from orcaview.application.structure_import import linked_orbital_paths, orbital_source, read_linked_orbitals
from orcaview.cli_io import check_output, load_session, write_text
from orcaview.io.molden_orbitals import MoldenOrbitals
from orcaview.results.field_catalog import DEFAULT_DENSITY_LEVEL, DEFAULT_ESP_LIMIT, FIELD_SPECS


def register(sub):
    parser = sub.add_parser("wavefunction", help="Compute localization fields, atomic populations and natural bond orbitals")
    commands = parser.add_subparsers(dest="analysis", required=True)
    field = commands.add_parser("field", help="Calculate a real-space scalar field and write a Gaussian Cube")
    field.add_argument("field", choices=tuple(FIELD_SPECS))
    surface = commands.add_parser("surface-esp", help="Write an ESP-colored electron-density isosurface as PLY")
    surface.add_argument("--isovalue", type=float, default=DEFAULT_DENSITY_LEVEL, help="Electron density in e/bohr³")
    surface.add_argument("--color-limit", type=float, default=DEFAULT_ESP_LIMIT, help="Symmetric color limit in Eh/e")
    for cmd, padding in ((field, 2.), (surface, 3.)):
        cmd.add_argument("--spacing", type=float, default=.2, help="Grid spacing in angstroms (default 0.20)")
        cmd.add_argument("--padding", type=float, default=padding, help=f"Margin around the nuclei in angstroms (default {padding:g})")
    pop = commands.add_parser("populations", help="Calculate atomic charges and spin populations")
    pop.add_argument("--method", choices=("mulliken", "lowdin", "npa"), default="mulliken")
    pop.add_argument("--format", choices=("json", "csv"), default="json")
    nbo = commands.add_parser("nbo", help="Run OrcaView's one- and two-center natural bond orbital analysis")
    nbo.add_argument("--threshold", type=float, default=.95, help="Fraction of full occupancy (default 0.95)")
    from orcaview.cli_orbitals import register as register_orbitals
    register_orbitals(commands)
    for cmd in (field, surface, pop, nbo):
        cmd.add_argument("input", type=Path, help="Molden, a supported ORCA orbital binary, or a linked OrcaView project")
        cmd.add_argument("-o", "--output", type=Path, required=cmd in (field, surface))
        cmd.set_defaults(handler=run)


def run(args):
    try:
        from orcaview.results.localization_fields import field_cube
        from orcaview.results.natural_bonds import natural_bonds
        from orcaview.results.wavefunction_density import atomic_populations
    except ModuleNotFoundError as exc:
        if exc.name != "numpy":
            raise
        raise ValueError("Wavefunction analysis requires NumPy. Install the GUI dependencies or NumPy.") from exc
    from orcaview.io.cube_export import write_field_cube

    _, wave = orbital_input(args.input, args.output)
    if not isinstance(wave, MoldenOrbitals):
        raise ValueError("Open a wavefunction with basis functions and orbital coefficients.")
    if args.analysis == "surface-esp":
        from orcaview.io.esp_surface_export import write_esp_ply
        from orcaview.results.electrostatic_surface import map_esp_surface, prepare_esp_surface
        if str(args.output) == "-":
            raise ValueError("Choose a named PLY output file.")
        cube, potential = prepare_esp_surface(wave, args.spacing, args.padding)
        mesh = map_esp_surface(cube, potential, args.isovalue, args.color_limit)
        write_esp_ply(args.output, mesh, args.isovalue)
    elif args.analysis == "field":
        if str(args.output) == "-":
            raise ValueError("Choose a named Cube output file.")
        write_field_cube(args.output, field_cube(wave, args.field, args.spacing, args.padding), wave.core_electrons)
    elif args.analysis == "populations":
        rows = [asdict(row) for row in atomic_populations(wave, args.method)]
        if args.format == "csv":
            buffer = StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
            write_text(args.output, buffer.getvalue())
        else:
            write_text(args.output, json.dumps(dict(method=args.method, atoms=rows), indent=2) + "\n")
    else:
        report = natural_bonds(wave, args.threshold).report()
        write_text(args.output, json.dumps(report, indent=2) + "\n")
    return 0


def orbital_input(path, output=None):
    """Resolve the packaged or linked source and protect every input from output overwrites."""
    check_output(path, output)
    session = load_session(path)
    source = orbital_source(session)
    if source:
        for original in linked_orbital_paths(source, path):
            if original.is_file():
                check_output(original, output)
    wave = session.molden_orbitals or session.cube_grid
    if wave is None and source:
        wave = read_linked_orbitals(source, path)
    if wave is None:
        raise ValueError("Open a Molden wavefunction, supported ORCA orbital file or Gaussian Cube.")
    return source, wave
