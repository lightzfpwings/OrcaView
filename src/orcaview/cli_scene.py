"""Configure the desktop scene and render structure and vibration exports."""

from dataclasses import replace
import math
from pathlib import Path

from orcaview.appearance import AppearanceStore, read_palette


def _appearance(args, store):
    fields = {k: getattr(args, k) for k in ("model", "atom_scale", "bond_scale", "bond_distance_factor")
              if getattr(args, k) is not None}
    if args.palette is not None:
        if args.palette not in store.palettes():
            raise ValueError(f"Unknown color pack: {args.palette}")
        fields["palette_id"] = args.palette
    settings = replace(store.load(), **fields)
    colors = read_palette(args.color_pack).colors if args.color_pack else store.overrides(settings.palette_id)
    return settings, colors


def _camera(view, args):
    from PySide6.QtCore import QPointF

    if not .3 <= args.zoom <= 4 or not all(map(math.isfinite, args.pan)):
        raise ValueError("Use a zoom from 0.3 to 4 and finite pan offsets")
    for axis, degrees in args.rotate:
        view.rotate_view(axis, degrees)
    view.zoom = args.zoom
    view._pan = QPointF(*args.pan)
    view.labels = args.labels
    view.update()


def _configure_window(window, args, *, already_open=False):
    from orcaview.application.structure_import import OpenedTrajectory, open_file_format
    from orcaview.cli_io import load_session
    from orcaview.gui.result_import import LogJobChoices

    page = {"input": window.input_page, "design": window.design_panel, "result": window.foundation_panel,
            "orbitals": window.orbital_panel}
    selected_result = args.dataset is not None or args.snapshot is not None
    if selected_result and (not args.input or args.workspace not in (None, "result")):
        raise ValueError("To select a result, open an input file in the Result workspace")
    if args.input and not already_open:
        path = Path(args.input)
        fmt = open_file_format(path.expanduser())
        if fmt == "orca-gbw" and not args.screenshot:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: window.open_gbw(path, lambda: _configure_window(window, args, already_open=True)))
            return
        default = None if fmt == "orca-output" else window.default_calculation
        log_for_input = fmt == "orca-output" and args.workspace == "input"
        session = load_session(path, finite=args.finite, calculation=default, allow_trajectory=True,
                               log_for_input=log_for_input)
        if isinstance(session, OpenedTrajectory):
            if selected_result:
                raise ValueError("An XYZ trajectory has frames but no calculated datasets.")
            if args.workspace is None:
                window.workspace_tabs.setCurrentWidget(window.foundation_panel)
            dialog = window._show_trajectory(path, session)
            if args.window_size is not None:
                dialog.resize(*args.window_size)
            settings, colors = _appearance(args, window.appearance_store)
            dialog.preview.viewport.set_appearance(settings, colors)
            return
        project = str(path) if fmt == "orcaview-project" else None
        if isinstance(session, LogJobChoices):
            if args.screenshot and len(session.jobs) > 1:
                raise ValueError("Open the compound log interactively to choose an input job")
            if not window._choose_log_job(path, session, mark_dirty=False):
                return
        elif project is None and session.log_report is not None and not session.molecule.atoms:
            if selected_result:
                raise ValueError("This log contains no bound molecular dataset or geometry")
            if args.workspace in ("input", "design"):
                raise ValueError("The log contains results only. Open it in the Result workspace")
            window._show_log_only(path, session.log_report)
        elif log_for_input:
            window._show_native_result(path, session, show_input=True, mark_dirty=False)
        else:
            if fmt in ("xyz", "orca-output") or session.log_report is not None or session.document.records()[1]:
                window.open_result_session(session, mark_dirty=False, project_path=project, opened_path=path, message="")
            else:
                window.session = session
                window._load_controls(project_path=project, opened_path=path)
                if (session.molden_orbitals or session.cube_grid) and args.workspace is None:
                    window.workspace_tabs.setCurrentWidget(window.orbital_panel)
                else:
                    window.workspace_tabs.setCurrentWidget(window.input_page if session.molecule.atoms else window.design_panel)
    if selected_result:
        window.workspace_tabs.setCurrentWidget(page["result"])
        result = window.foundation_panel
        if args.dataset is not None:
            result.view_dataset(args.dataset)
        else:
            result.view_geometry(_snapshot(window.session.document, args.snapshot).ref)
    elif args.workspace is not None:
        if args.workspace == "orbitals":
            window.orbital_panel.finish_loading()
            if window.orbital_panel.wave is None:
                raise ValueError(window.orbital_panel.status.text() or "Open a Molden wavefunction or a Cube file.")
        window.workspace_tabs.setCurrentWidget(page[args.workspace])
    if args.screenshot and window.workspace_tabs.currentWidget() is window.orbital_panel:
        window.orbital_panel.finish_for_capture()
        window.statusBar().clearMessage()
    _layout(window, args)
    settings, colors = _appearance(args, window.appearance_store)
    window.appearance = settings
    window.labels_action.setChecked(args.labels)
    for view in window._viewports:
        view.set_appearance(settings, colors)
        _camera(view, args)
    window.design_panel.canvas.set_element_colors(colors)
    if args.select:
        indices = [n - 1 for n in args.select]
        view = window._active_viewport()
        if (not view.molecule or len(set(indices)) != len(indices)
                or any(i < 0 or i >= len(view.molecule.atoms) for i in indices)):
            raise ValueError("Select distinct atom numbers present in the current geometry")
        if view is window.design_panel.viewport:
            window.design_panel._select(indices)
        else:
            if len(indices) > 2:
                raise ValueError("Input and Result workspaces support selecting up to two atoms")
            view.selected = indices
            view.selection_changed.emit(indices)
            view.update()


def _layout(window, args):
    if args.window_size:
        w, h = args.window_size
        if not window.minimumWidth() <= w <= 16_384 or not window.minimumHeight() <= h <= 16_384 or w * h > 32_000_000:
            raise ValueError(f"Window size must be at least {window.minimumWidth()} x {window.minimumHeight()} "
                             "and fit the image export size limits")
        window.resize(w, h)
    docks = {"navigation": window.tree_dock, "inspector": window.inspector_dock, "bottom": window.bottom_dock}
    if set(args.show_panel).intersection(args.hide_panel):
        raise ValueError("A panel cannot be both shown and hidden")
    for name in args.hide_panel:
        docks[name].hide()
    for name in args.show_panel:
        docks[name].show()
    if args.bottom_tab:
        tabs = {"input": window.input_preview, "summary": window.output_summary, "log": window.log}
        window.tabs.setCurrentWidget(tabs[args.bottom_tab])
    if args.rotation_step is not None:
        if not window.rotation_angle.minimum() <= args.rotation_step <= window.rotation_angle.maximum():
            raise ValueError("Rotation button step must be between 0 and 360 degrees")
        window.rotation_angle.setValue(args.rotation_step)


def _snapshot(document, snapshot_id):
    if snapshot_id is None:
        return document.head
    for snapshot in document.records()[0]:
        if snapshot.ref.snapshot_id == snapshot_id:
            return snapshot
    raise ValueError(f"Unknown geometry snapshot: {snapshot_id}")


def _render_structure(args):
    from orcaview.cli_io import load_session
    from orcaview.gui.structure_export import save_structure_image, validate_structure_size

    fmt = Path(args.output).suffix.lstrip(".")
    width = args.width * args.scale if args.canvas_width is None else args.canvas_width
    height = args.height * args.scale if args.canvas_height is None else args.canvas_height
    validate_structure_size(args.width, args.height, "PDF")
    validate_structure_size(width, height, fmt, scale=args.scale)
    session = load_session(Path(args.input), finite=args.finite)
    snapshot = _snapshot(session.document, args.snapshot)
    population = None
    if args.population is not None:
        from orcaview.cli_results import pick_dataset
        from orcaview.gui.population_map import PALETTES, PopulationMap, PopulationStyle, available_populations

        if args.view != "3d":
            raise ValueError("Atomic populations require the 3D view")
        data = pick_dataset(session.document.records()[1], args.population, snapshot.ref if args.snapshot is not None else None)
        frame = session.document.resolve(data.geometry)
        if args.snapshot is not None and snapshot.ref != frame.ref:
            raise ValueError("The selected population belongs to a different geometry")
        if not available_populations((data,), frame.ref):
            raise ValueError("The selected dataset has no available atomic population values")
        snapshot = frame
        palette_name = {"rwb": "RWB", "bwr": "BWR", "rainbow": "Rainbow", "bw": "Black–white"}[args.population_scale or "rwb"]
        mode = args.population_mode or "both"
        range_mode = "manual" if args.population_range else "symmetric" if args.population_symmetric else "data"
        style = PopulationStyle(tuple(args.population_colors or PALETTES[palette_name]), range_mode,
                                *(args.population_range or (-1., 1.)), labels=mode != "colors", color_atoms=mode != "labels",
                                digits=3 if args.population_digits is None else args.population_digits, midpoint=args.population_midpoint)
        population = PopulationMap(data, snapshot, style)
    elif any((args.population_mode, args.population_scale, args.population_colors, args.population_range,
              args.population_symmetric, args.population_digits is not None, args.population_midpoint is not None)):
        raise ValueError("Population display settings require --population")
    if not snapshot.molecule.atoms:
        raise ValueError("The selected geometry contains no atoms to render")
    settings, colors = _appearance(args, AppearanceStore())
    if args.view == "2d":
        if (args.rotate or args.zoom != 1 or any(args.pan) or args.model or args.labels or
                any(v is not None for v in (args.atom_scale, args.bond_scale, args.bond_distance_factor))):
            raise ValueError("Model, 3D camera, sizing, inference and atom label options require --view 3d")
        from orcaview.application.polymer_sketch import sketch_annotations
        from orcaview.gui.design_canvas import DesignCanvas

        view = DesignCanvas()
        view.setMinimumSize(1, 1)
        view.resize(args.width, args.height)
        view.set_element_colors(colors)
        roles, links = sketch_annotations(session.document, snapshot)
        view.set_molecule(session.document.molecule_with_topology(snapshot, sketch=True),
                          fit=True, independent_sketch=snapshot.sketch_xy is not None,
                          polymer_roles=roles, backbone_links=links)
    else:
        from orcaview.gui.viewport import MoleculeViewport

        view = MoleculeViewport()
        view.setMinimumSize(1, 1)
        view.resize(args.width, args.height)
        view.set_appearance(settings, colors)
        view.set_molecule(session.document.molecule_with_topology(snapshot))
        view.population_map = population
        _camera(view, args)
    save_structure_image(view, args.output, fmt, width, height, transparent=args.transparent, scale=args.scale)


def _render_vibration(args):
    from orcaview.cli_io import load_session
    from orcaview.core.models import Molecule
    from orcaview.gui.normal_mode_export import save_mode_animation
    from orcaview.gui.viewport import NormalModeViewport

    report = load_session(Path(args.input), finite=args.finite).log_report
    if not report or not report.normal_modes:
        raise ValueError("No complete normal modes with matching coordinates were found")
    groups = report.normal_modes
    if args.group is None and len(groups) > 1:
        raise ValueError(f"This report contains {len(groups)} normal-mode groups. Select one with --group")
    number = 1 if args.group is None else args.group
    if not 1 <= number <= len(groups):
        raise ValueError(f"Normal-mode group must be from 1 to {len(groups)}")
    group = groups[number - 1]
    mode = next((mode for mode in group.modes if mode.index == args.mode), None)
    if mode is None:
        raise ValueError(f"Group {number} has no printable displacement vectors for mode {args.mode}. "
                         "Use results --normal-modes to inspect the available mode numbers")
    view = NormalModeViewport()
    view.resize(800, 600)
    view.set_appearance(*_appearance(args, AppearanceStore()))
    view.set_equilibrium(Molecule(group.title, group.atoms))
    view.set_mode(mode.displacements)
    _camera(view, args)
    save_mode_animation(view, Path(args.output), amplitude=args.amplitude, speed=args.speed)
