"""Apply an orbital selection to the desktop surface renderer for GUI startup and file export."""

import math
from pathlib import Path
import re

from orcaview.cli_orbitals import selected_indices
from orcaview.io.cube import CubeData


def configure_orbital_view(window, args):
    flags = (args.orbital_set, args.spin, args.orbital, args.field_id, args.isovalue,
             args.surface_quality, args.phase_colors, args.phase_palette)
    if all(value is None for value in flags):
        return
    panel = window.orbital_panel
    if window.workspace_tabs.currentWidget() is not panel:
        raise ValueError("Orbital display options require the Orbitals workspace.")
    configure_panel(panel, args)


def configure_panel(panel, args):
    from PySide6.QtCore import QSignalBlocker
    from orcaview.gui.orbital_controls import PHASE_PALETTES

    panel.finish_loading()
    if panel.wave is None:
        raise ValueError(panel.status.text() or "Open a wavefunction or Cube to render its orbitals.")
    panel.activate()
    if args.orbital_set is not None:
        choice = panel.representation.findData(args.orbital_set)
        if isinstance(panel.wave, CubeData) or choice < 0:
            raise ValueError("This wavefunction has no requested orbital set.")
        panel.representation.setCurrentIndex(choice)
    while panel._deriving:
        panel._finish(wait=True)
    if args.orbital_set == "natural" and panel.wave.kind != "natural":
        raise ValueError(panel.status.text() or "Could not derive natural orbitals.")
    if args.spin is not None:
        choice = panel.spin.findData(args.spin.capitalize())
        if isinstance(panel.wave, CubeData) or choice < 0:
            raise ValueError("The requested spin channel is unavailable.")
        panel.spin.setCurrentIndex(choice)
    if args.orbital is not None or args.field_id is not None:
        allowed = set(selected_indices(panel.wave, args))
        rows = [r for r, i in enumerate(panel._rows) if i in allowed]
        if len(rows) != 1:
            raise ValueError("Choose a specific orbital within the selected spin channel, or a Cube field.")
        panel.table.setCurrentCell(rows[0], 0)
    if args.isovalue is not None:
        if not math.isfinite(args.isovalue) or not panel.level.minimum() <= args.isovalue <= panel.level.maximum():
            raise ValueError(f"Isovalue must be between {panel.level.minimum():g} and {panel.level.maximum():g}.")
        panel.level.setValue(args.isovalue)
    if args.surface_quality:
        with QSignalBlocker(panel.quality):
            panel.quality.setCurrentIndex(panel.quality.findData(args.surface_quality))
        panel._request_surface()
    if args.phase_colors or args.phase_palette:
        if args.phase_colors:
            if not all(re.fullmatch(r"#[0-9a-fA-F]{6}", color) for color in args.phase_colors):
                raise ValueError("Use two phase colors in #RRGGBB notation.")
            name, colors = "custom", tuple(args.phase_colors)
            panel._custom_colors = colors
        else:
            name = next((key for key in PHASE_PALETTES if key.casefold() == args.phase_palette.casefold()), None)
            if name is None:
                raise ValueError("Choose a phase palette: " + ", ".join(PHASE_PALETTES))
            colors = PHASE_PALETTES[name]
        with QSignalBlocker(panel.palette_choice):
            panel.palette_choice.setCurrentIndex(panel.palette_choice.findData(name))
        panel.colors = dict(zip((1, -1), colors))
        panel._show_colors()


def analysis_surface(wave, args):
    """Use the same NBO and potential-mapping backends as the wavefunction dialog."""
    from orcaview.results.field_catalog import DEFAULT_DENSITY_LEVEL, DEFAULT_ESP_LIMIT
    from orcaview.results.orbital_surface import make_orbital_surface

    if not args.surface_esp and any(v is not None for v in (args.padding, args.spacing, args.color_limit)):
        raise ValueError("Grid spacing, padding and color limits require --surface-esp.")
    if args.threshold is not None and args.nbo is None:
        raise ValueError("--threshold requires --nbo.")
    if not args.surface_esp and args.nbo is None:
        return None
    if isinstance(wave, CubeData) or any(v is not None for v in (args.field_id, args.orbital_set, args.orbital, args.spin)):
        raise ValueError("Select the analyzed surface from a wavefunction with orbital coefficients.")
    if args.nbo is not None:
        from orcaview.results.natural_bonds import natural_bonds

        analysis = natural_bonds(wave, .95 if args.threshold is None else args.threshold)
        if not 1 <= args.nbo <= len(analysis.orbitals):
            raise ValueError("NBO number is outside the wavefunction nbo report.")
        return make_orbital_surface(analysis.wave, args.nbo-1, .05 if args.isovalue is None else args.isovalue,
                                    quality=args.surface_quality or "standard")
    if args.phase_palette or args.phase_colors or args.surface_quality:
        raise ValueError("An ESP-mapped surface uses the potential color scale and spacing.")
    from orcaview.results.electrostatic_surface import map_esp_surface, prepare_esp_surface
    grid, potential = prepare_esp_surface(wave, .2 if args.spacing is None else args.spacing,
                                          3. if args.padding is None else args.padding)
    return map_esp_surface(grid, potential, DEFAULT_DENSITY_LEVEL if args.isovalue is None else args.isovalue,
                           DEFAULT_ESP_LIMIT if args.color_limit is None else args.color_limit)


def render_orbital(args):
    from orcaview.appearance import AppearanceStore
    from orcaview.cli_scene import _appearance, _camera
    from orcaview.cli_wavefunction import orbital_input
    from orcaview.gui.orbital_panel import OrbitalPanel
    from orcaview.gui.structure_export import save_structure_image, validate_structure_size

    fmt = Path(args.output).suffix.lstrip(".")
    width = args.width * args.scale if args.canvas_width is None else args.canvas_width
    height = args.height * args.scale if args.canvas_height is None else args.canvas_height
    validate_structure_size(args.width, args.height, "PDF")
    validate_structure_size(width, height, fmt, scale=args.scale)
    if args.transparent and fmt.lower() not in ("png", "pdf"):
        raise ValueError("Transparent backgrounds require PNG or PDF.")
    source, wave = orbital_input(args.input, args.output)
    mesh = analysis_surface(wave, args)
    panel = OrbitalPanel()
    try:
        view = panel.viewport
        if mesh is None:
            panel.set_source(source, wave, args.input)
            configure_panel(panel, args)
            panel.finish_for_capture()
        else:
            view.set_molecule(wave.molecule)
            view.set_surface(mesh)
            if args.phase_colors or args.phase_palette:
                from orcaview.gui.orbital_controls import PHASE_PALETTES
                colors = args.phase_colors or PHASE_PALETTES.get(args.phase_palette)
                if not colors or not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in colors):
                    raise ValueError("Use a named palette or two #RRGGBB colors.")
                view.set_phase_colors(dict(zip((1, -1), colors)))
        view.setMinimumSize(1, 1)
        view.resize(args.width, args.height)
        view.set_appearance(*_appearance(args, AppearanceStore()))
        _camera(view, args)
        save_structure_image(view, args.output, fmt, width, height, args.transparent, scale=args.scale)
    finally:
        panel.shutdown()
        panel.close()
