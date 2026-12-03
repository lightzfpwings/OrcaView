"""Export an optimization, IRC or NEB energy curve using the desktop plot."""

import argparse
from pathlib import Path

from orcaview.cli_io import check_output, load_session
from orcaview.cli_result_paths import scope_report
from orcaview.results.optimization import optimization_runs


def register(sub):
    cmd = sub.add_parser("curve", help="Export an optimization, IRC or NEB energy curve")
    cmd.add_argument("input", type=Path)
    cmd.add_argument("output", type=Path, help="PNG, JPG, BMP or PDF output")
    cmd.add_argument("--kind", choices=("optimization", "irc", "neb"), required=True)
    cmd.add_argument("--run", type=int, help="One-based run or path number in the results inventory")
    cmd.add_argument("--point", type=int, help="Highlight a one-based table row")
    cmd.add_argument("--log-job", help="Select a job before choosing the run")
    cmd.add_argument("--relative", action=argparse.BooleanOptionalAction, default=None,
                     help="Optimization in mEh or NEB in kcal/mol relative to the first point")
    cmd.add_argument("--width", type=int, default=900)
    cmd.add_argument("--height", type=int, default=500)
    cmd.add_argument("--scale", type=int, choices=range(1, 9), default=1)
    cmd.set_defaults(handler=export)


def export(args):
    from orcaview.cli_render import run_offscreen

    check_output(args.input, args.output)
    return run_offscreen("curve", args)


def render_curve(args):
    from orcaview.gui.irc_dialog import _IrcPlot
    from orcaview.gui.neb_dialog import _BandPlot
    from orcaview.gui.optimization_curve import _EnergyPlot
    from orcaview.gui.structure_export import capture_drawing, save_structure_image, validate_structure_size
    from orcaview.i18n import tr

    report = load_session(args.input).log_report
    if args.log_job is not None:
        report = scope_report(report, args.log_job)
    if args.kind == "optimization":
        runs, widget = optimization_runs(report), _EnergyPlot()
    elif args.kind == "irc":
        runs, widget = getattr(report, "irc_paths", ()), _IrcPlot()
    else:
        runs, widget = getattr(report, "neb_paths", ()), _BandPlot()
    if not runs:
        raise ValueError(f"No {args.kind} curves were found.")
    choice = 1 if args.run is None and len(runs) == 1 else args.run
    if choice is None or not 1 <= choice <= len(runs):
        raise ValueError(f"Select a --run from 1 through {len(runs)}.")
    widget.points = runs[choice - 1].points
    if args.kind == "irc":
        if args.relative:
            raise ValueError("The IRC plot uses absolute energies in Eh.")
        first = widget.points[0]
        downhill = first.coordinate == 0 and not first.is_transition_state
        widget.positive_direction = tr("Downhill IRC") if downhill else tr("Forward IRC")
    elif args.relative is not None:
        widget.relative = args.relative
    if args.point is not None:
        if not 1 <= args.point <= len(widget.points):
            raise ValueError(f"Select a --point from 1 through {len(widget.points)}.")
        widget.row = args.point - 1
    if args.width < widget.minimumWidth() or args.height < widget.minimumHeight():
        raise ValueError(f"Curve width and height must be at least {widget.minimumWidth()} × {widget.minimumHeight()}.")
    fmt = Path(args.output).suffix.lstrip(".")
    width, height = args.width * args.scale, args.height * args.scale
    validate_structure_size(width, height, fmt, scale=args.scale)
    widget.resize(args.width, args.height)
    snapshot = capture_drawing(widget.size(), widget._draw)
    save_structure_image(snapshot, args.output, fmt, width, height, scale=args.scale)
