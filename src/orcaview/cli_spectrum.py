"""Inspect printed spectrum tables and export the same plots as the desktop."""
import argparse
from pathlib import Path
import re

from orcaview.cli_results import _delimited, _json, _pick, _spectrum_entries
from orcaview.results.nmr import coupling_pairs, default_shape, plot_source
from orcaview.results.spectrum_profile import PLOT_SIZES, PlotProfile, PlotStyle, spectrum_csv

IMAGE_FORMATS = ("png", "jpg", "jpeg", "bmp", "pdf")


def register(sub):
    spectrum = sub.add_parser("spectrum", help="List spectra or export a printed table, sticks, sampled curve or image")
    spectrum.add_argument("input", type=Path, help="ORCA log or OrcaView project containing a log")
    spectrum.add_argument("--log-job", help="Select a printed job number or label within a compound report")
    spectrum.add_argument("--table", metavar="NUMBER_OR_KIND", help="One-based table number, unique kind or title")
    spectrum.add_argument("--format", choices=("table", "sticks", "curve", "png", "jpg", "jpeg", "bmp", "pdf"),
                          help="CSV table, printed sticks, sampled curve, or plot image")
    spectrum.add_argument("-o", "--output", type=Path, help="Output path (required for images)")
    spectrum.add_argument("--unit", choices=("nm", "eV", "cm-1", "cm⁻¹", "ppm"))
    spectrum.add_argument("--element", help="Element for an NMR plot (defaults to H when present)")
    spectrum.add_argument("--reference-ppm", type=float, help="Reference shielding for that element, for δ = σref − σ")
    spectrum.add_argument("--shape", choices=("gaussian", "lorentzian", "pseudo-voigt"),
                          help="Line shape (NMR defaults to Lorentzian, other spectra to Gaussian)")
    spectrum.add_argument("--fwhm", type=float, help="Full width at half maximum in the selected axis unit")
    spectrum.add_argument("--mix", type=float, default=.5, help="Lorentzian fraction for pseudo-Voigt (0–1)")
    spectrum.add_argument("--points", type=int, default=1201, help="Base sampling grid (2–20001)")
    spectrum.add_argument("--range", nargs=2, type=float, metavar=("LOW", "HIGH"),
                          help="Set the x-axis limits in the selected unit")
    spectrum.add_argument("--normalize", action="store_true", help="Normalize by the largest absolute curve height")
    spectrum.add_argument("--reverse", action=argparse.BooleanOptionalAction, default=None,
                          help="Reverse the plotted x-axis (default follows spectrum type)")
    spectrum.add_argument("--grid", action=argparse.BooleanOptionalAction, default=True)
    spectrum.add_argument("--layers", choices=("both", "curve", "sticks"), default="both")
    spectrum.add_argument("--color", default=PlotStyle.color, help="Curve color in #RRGGBB")
    spectrum.add_argument("--stroke-width", type=float, default=PlotStyle.stroke_width,
                          help="Curve width in logical pixels (0.5–6)")
    spectrum.add_argument("--ratio", choices=PLOT_SIZES, default="original")
    spectrum.add_argument("--scale", type=int, choices=range(1, 9), default=2)
    spectrum.add_argument("--canvas-width", type=int, help="Final canvas width in pixels")
    spectrum.add_argument("--canvas-height", type=int, help="Final canvas height in pixels")
    spectrum.add_argument("--transparent", action="store_true", help="Transparent PNG or PDF background")
    spectrum.set_defaults(handler=_spectrum)


def _selected_spectrum(args, report):
    if not report or not report.spectra:
        raise ValueError("This file contains no printed spectrum tables.")
    return _pick(report.spectra, args.table, lambda t: (t.kind, t.title), "spectrum")


def _spectrum_source(table, args):
    source = plot_source(table, "cm⁻¹" if args.unit == "cm-1" else args.unit,
                         element=args.element, reference=args.reference_ppm)
    if source is None:
        if coupling_pairs(table):
            raise ValueError("Choose --format png for a signed J plot or --format table for the printed nucleus pairs.")
        raise ValueError("This table has no printed stick strengths. Choose --format table to export its columns.")
    return source


def _profile(source, args):
    width = source.default_fwhm if args.fwhm is None else args.fwhm
    return PlotProfile.setup(source, args.shape or default_shape(source), width, args.mix, args.range, args.points).sampled()


def _spectrum(args):
    from orcaview.cli_io import check_output, load_session, write_text

    check_output(args.input, args.output)
    kind = args.format
    if kind is None and args.output:
        suffix = args.output.suffix.lower().lstrip(".")
        kind = suffix if suffix in IMAGE_FORMATS else None
    if kind in (None, "table") and (args.element is not None or args.reference_ppm is not None):
        raise ValueError("Choose --format sticks, curve or png to plot NMR positions. The table contains the raw values.")
    if kind in IMAGE_FORMATS:
        if args.output is None or str(args.output) == "-":
            raise ValueError("Image export requires --output FILE.")
        args.format = kind
        from orcaview.cli_render import run_offscreen
        return run_offscreen("spectrum", args)
    report = load_session(args.input).log_report
    if args.log_job is not None:
        from orcaview.cli_result_paths import scope_report
        report = scope_report(report, args.log_job)
    if args.table is None and kind is None:
        text = _json(_spectrum_entries(report))
    else:
        table = _selected_spectrum(args, report)
        if kind is None or kind == "table":
            text = _delimited(table.columns, table.rows)
        else:
            source = _spectrum_source(table, args)
            if kind == "curve":
                profile = _profile(source, args)
                scale = profile.peak_height if args.normalize and profile.peak_height else 1.0
                text = spectrum_csv(source, profile.curve, normalized=args.normalize, scale=scale)
            else:
                text = spectrum_csv(source)
    write_text(args.output, text)
    return 0


def render_spectrum_image(args):
    """Called in a Qt worker configured for offscreen drawing."""
    from orcaview.cli_io import load_session
    from orcaview.gui.nmr_couplings import CouplingFigure
    from orcaview.gui.result_display import report_text
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import QApplication
    from orcaview.gui.spectrum_figure import SpectrumFigure
    from orcaview.gui.spectrum_preview_export import capture_preview
    from orcaview.gui.structure_export import save_structure_image
    from orcaview.i18n import tr

    report = load_session(Path(args.input)).log_report
    if args.log_job is not None:
        from orcaview.cli_result_paths import scope_report
        report = scope_report(report, args.log_job)
    table = _selected_spectrum(args, report)
    size = QSize(*PLOT_SIZES[args.ratio])
    width = args.canvas_width if args.canvas_width is not None else size.width() * args.scale
    height = args.canvas_height if args.canvas_height is not None else size.height() * args.scale
    if args.transparent and args.format not in ("png", "pdf"):
        raise ValueError("Transparent backgrounds require PNG or PDF.")

    def save(snapshot):
        save_structure_image(snapshot, args.output, args.format, width, height, args.transparent, scale=args.scale)

    pairs = coupling_pairs(table)
    if pairs or table.kind == "vibrations":
        if (any(value is not None for value in (args.element, args.reference_ppm, args.unit, args.shape, args.fwhm,
                                                args.range, args.reverse)) or args.normalize or args.layers != "both"
                or args.points != 1201 or args.mix != .5 or args.color != PlotStyle.color
                or args.stroke_width != PlotStyle.stroke_width):
            raise ValueError("This table shows printed positions or nucleus pairs. Line-shape options require a broadened spectrum.")
        if pairs:
            figure = CouplingFigure(report_text(table.title), pairs)
            save(figure.capture(args.grid, size))
        else:
            samples = [(row[1], None) for row in table.rows if len(row) > 1 and isinstance(row[1], (float, int))]
            save(capture_preview(table, samples, tr("Mode positions"), "cm⁻¹", QApplication.font(), args.grid, size))
        return 0
    source = _spectrum_source(table, args)
    if not re.fullmatch(r"#[\da-fA-F]{6}", args.color, re.ASCII):
        raise ValueError("The curve color must use #RRGGBB.")
    if not .5 <= args.stroke_width <= 6:
        raise ValueError("The curve width must be between 0.5 and 6 pixels.")
    figure = SpectrumFigure()
    figure.title = report_text(table.title)
    figure.profile = _profile(source, args)
    figure.style = PlotStyle(reverse=source.reversed_axis if args.reverse is None else args.reverse,
                             layers=args.layers, grid=args.grid, normalized=args.normalize,
                             color=args.color, stroke_width=args.stroke_width)
    save(figure.capture(args.grid, size))
    return 0
