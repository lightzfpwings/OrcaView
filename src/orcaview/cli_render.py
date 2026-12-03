"""Desktop display and background image commands. Importing this module does not load Qt."""

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

from orcaview.appearance import MODEL_LABELS
from orcaview.cli_import_options import add_rdkit_options
from orcaview.results.vibration_playback import AMPLITUDE_RANGE, DEFAULT_AMPLITUDE, DEFAULT_SPEED, SPEED_RANGE
from orcaview.cli_scene import _configure_window, _render_structure, _render_vibration


def _rotation(value):
    axis, separator, angle = value.lower().partition(":")
    if axis not in ("x", "y", "z") or not separator:
        raise argparse.ArgumentTypeError("Use AXIS:DEGREES, for example y:-30")
    try:
        degrees = float(angle)
    except ValueError:
        raise argparse.ArgumentTypeError("Rotation requires a finite angle in degrees") from None
    if not math.isfinite(degrees):
        raise argparse.ArgumentTypeError("Rotation requires a finite angle in degrees")
    return axis, degrees


def _view_options(parser):
    parser.add_argument("--finite", action="store_true", help="Import a periodic cell as a finite structure")
    parser.add_argument("--labels", action="store_true", help="Show element symbols and atom numbers in 3D")
    parser.add_argument("--view-along", choices=("x", "y", "z"), help="Face a positive displayed axis before rotations")
    parser.add_argument("--rotate", type=_rotation, action="append", default=[], metavar="AXIS:DEGREES",
                        help="Rotate about a screen axis, e.g. y:-30. Repeat in the desired order")
    parser.add_argument("--zoom", type=float, default=1, help="Magnification, 0.3 to 4, or up to 8 for a polymer view")
    parser.add_argument("--pan", type=float, nargs=2, metavar=("X", "Y"), default=(0, 0),
                        help="Shift the 3D view by logical pixels, positive right and down")
    parser.add_argument("--model", choices=MODEL_LABELS)
    parser.add_argument("--atom-scale", type=float)
    parser.add_argument("--bond-scale", type=float)
    parser.add_argument("--bond-distance-factor", type=float)
    colors = parser.add_mutually_exclusive_group()
    colors.add_argument("--palette", help="ID of an installed color pack, or default")
    colors.add_argument("--color-pack", type=Path, help="Use a local palette JSON file for this command")


def add_gui_options(gui):
    gui.add_argument("input", type=Path, nargs="?", help="Structure, project or ORCA output to open")
    gui.add_argument("--shell-open", action="store_true", help=argparse.SUPPRESS)
    gui.add_argument("--workspace", choices=("input", "design", "result", "orbitals"))
    gui.add_argument("--screenshot", type=Path, help="Write a desktop screenshot offscreen, then exit")
    gui.add_argument("--window-size", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"))
    gui.add_argument("--bottom-tab", choices=("input", "summary", "log"))
    gui.add_argument("--show-panel", action="append", choices=("navigation", "inspector", "bottom"), default=[])
    gui.add_argument("--hide-panel", action="append", choices=("navigation", "inspector", "bottom"), default=[])
    gui.add_argument("--select", nargs="+", type=int, metavar="ATOM", help="Select 1-based atom numbers in the active page")
    gui.add_argument("--rotation-step", type=float, help="Set the desktop rotation button increment in degrees")
    gui.add_argument("--polymer-style", choices=("ribbon", "cartoon"), help="Select the left protein/DNA style in Design")
    gui.add_argument("--left-zoom", type=float, help="Frame the left polymer pane independently (0.3 to 8)")
    gui.add_argument("--left-pan", type=float, nargs=2, metavar=("X", "Y"), help="Offset the left polymer pane in pixels")
    selected = gui.add_mutually_exclusive_group()
    selected.add_argument("--dataset", help="Open the result dataset with this ID")
    selected.add_argument("--snapshot", help="Open the result geometry with this snapshot ID")
    selected.add_argument("--frame", type=int, help="Select a one-based XYZ or ORCA result frame")
    selected.add_argument("--log-job", help="Open a compound ORCA output job by its number or recorded label")
    from orcaview.cli_orbitals import add_view_options
    add_view_options(gui)
    _view_options(gui)
    add_rdkit_options(gui)


def register(parser_for):
    gui = parser_for("gui")
    add_gui_options(gui)
    gui.set_defaults(handler=launch_gui)

    parser = parser_for("render")
    parser.add_argument("input", type=Path, help="Structure, ORCA output or project")
    parser.add_argument("output", type=Path, help="Image filename; the extension selects the format")
    parser.add_argument("--view", choices=("3d", "2d", "ribbon", "cartoon"), default="3d",
                        help="Atomic model, XY sketch, or the protein/DNA Design backbone")
    geometry = parser.add_mutually_exclusive_group()
    geometry.add_argument("--snapshot", help="Export the specified project snapshot ID (default: current geometry)")
    geometry.add_argument("--frame", type=int, help="Export a one-based XYZ or ORCA result frame")
    geometry.add_argument("--log-job", help="Use the geometry of this numbered or named ORCA output job")
    parser.add_argument("--width", type=int, default=800, help="Logical view width before resolution scaling")
    parser.add_argument("--height", type=int, default=600, help="Logical view height before resolution scaling")
    parser.add_argument("--scale", type=int, default=1, choices=range(1, 9), help="Output pixels per logical pixel")
    parser.add_argument("--canvas-width", type=int, help="Final image width, centered around the scaled view")
    parser.add_argument("--canvas-height", type=int, help="Final image height, centered around the scaled view")
    parser.add_argument("--transparent", action="store_true", help="Export PNG or PDF with a transparent background")
    parser.add_argument("--population", metavar="DATASET", help="Show atomic populations by dataset kind, ID or inventory number")
    parser.add_argument("--population-mode", choices=("labels", "colors", "both"))
    palette = parser.add_mutually_exclusive_group()
    palette.add_argument("--population-scale", choices=("rwb", "bwr", "rainbow", "bw"))
    palette.add_argument("--population-colors", nargs="+", metavar="HEX", help="Ordered #RRGGBB color stops")
    limits = parser.add_mutually_exclusive_group()
    limits.add_argument("--population-range", type=float, nargs=2, metavar=("MIN", "MAX"))
    limits.add_argument("--population-symmetric", action="store_true", help="Use equal limits on either side of zero")
    parser.add_argument("--population-midpoint", type=float, help="Value assigned to the central color of a manual range")
    parser.add_argument("--population-digits", type=int, choices=range(9))
    _view_options(parser)
    add_rdkit_options(parser)
    parser.set_defaults(handler=render)

    motion = parser_for("vibration")
    motion.add_argument("input", type=Path, help="ORCA output or OrcaView project with normal-mode vectors")
    motion.add_argument("output", type=Path, help="Animation filename ending in .gif or .mp4")
    motion.add_argument("--mode", type=int, required=True, help="Mode number printed by ORCA")
    motion.add_argument("--group", type=int, help="One-based group from results (default: last complete calculation)")
    motion.add_argument("--amplitude", type=float, default=DEFAULT_AMPLITUDE,
                        help="Peak atomic displacement in angstroms (default: %(default)g)")
    motion.add_argument("--speed", type=float, default=DEFAULT_SPEED,
                        help="Playback cycles per second (default: %(default)g)")
    _view_options(motion)
    motion.set_defaults(handler=vibration)


def render(args):
    from orcaview.cli_io import check_output
    check_output(args.input, args.output)
    return run_offscreen("structure", args)


def vibration(args):
    from orcaview.cli_io import check_output

    check_output(args.input, args.output)
    if args.output.suffix.lower() not in (".gif", ".mp4"):
        raise ValueError("Choose a .gif or .mp4 animation filename")
    if not AMPLITUDE_RANGE[0] <= args.amplitude <= AMPLITUDE_RANGE[1]:
        raise ValueError(f"Amplitude must be from {AMPLITUDE_RANGE[0]:g} to {AMPLITUDE_RANGE[1]:g} angstroms")
    if not SPEED_RANGE[0] <= args.speed <= SPEED_RANGE[1]:
        raise ValueError(f"Playback speed must be from {SPEED_RANGE[0]:g} to {SPEED_RANGE[1]:g} cycles per second")
    return run_offscreen("vibration", args)


def _worker_command():
    if getattr(sys, "frozen", False):
        return [sys.executable, "--render-worker"], os.environ.copy()
    env = os.environ.copy()
    if sys.flags.isolated:
        return [sys.executable, "-I", "-m", "orcaview.cli_render"], env
    source = str(Path(__file__).resolve().parents[1])
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (source, env.get("PYTHONPATH"))))
    return [sys.executable, "-B", "-m", "orcaview.cli_render"], env


def _qt_worker(operation, args=None, *, timeout=None):
    # A broken platform plugin can abort inside native QApplication initialization.
    # Probe/display and offscreen work never initialize an unverified Qt backend in the CLI process.
    command, env = _worker_command()
    if operation != "probe":
        env["QT_QPA_PLATFORM"] = "offscreen"
    env["QT_MAC_DISABLE_FOREGROUND_APPLICATION_TRANSFORM"] = "1"
    values = {} if args is None else {k: v for k, v in vars(args).items() if not callable(v)}
    return subprocess.run(command + [operation], env=env, input=json.dumps(values, default=os.fspath).encode("utf-8"),
                          capture_output=True, timeout=timeout)


def run_offscreen(operation, args):
    timeout = float(os.environ.get("ORCAVIEW_RENDER_TIMEOUT", "300"))
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("ORCAVIEW_RENDER_TIMEOUT must be a positive number of seconds")
    try:
        result = _qt_worker(operation, args, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError(f"Background rendering timed out after {timeout:g} seconds") from None
    if result.returncode:
        # Native loader messages can contain many platform plugin paths; keep the actionable first line.
        error = result.stdout.decode("utf-8", "replace").strip()
        if not error:
            detail = result.stderr.decode("utf-8", "replace").strip().splitlines()
            error = "The offscreen renderer could not complete the image"
            if detail:
                error += ": " + detail[0]
        raise ValueError(error)
    return 0


def _desktop_candidate():
    if os.environ.get("ORCAVIEW_HEADLESS", "").lower() in ("1", "yes", "true", "on"):
        return False
    backend = os.environ.get("QT_QPA_PLATFORM", "").split(";")[0].split(":")[0].lower()
    if backend in ("offscreen", "minimal", "minimalegl", "vnc"):
        return False
    if sys.platform.startswith("linux"):
        if backend == "xcb":
            return bool(os.environ.get("DISPLAY"))
        if backend.startswith("wayland"):
            return bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("WAYLAND_SOCKET"))
        return bool(backend or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
                    or os.environ.get("WAYLAND_SOCKET"))
    if sys.platform == "darwin":
        if os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_TTY") or os.environ.get("SSH_CLIENT"):
            return False
        try:
            return os.stat("/dev/console").st_uid == os.getuid()
        except OSError:
            return False
    return True


def launch_gui(args):
    shell_open = getattr(args, "shell_open", False)
    if shell_open and (not args.input or args.screenshot):
        raise ValueError("Shell file opening requires a path for the desktop window.")
    if args.screenshot:
        from orcaview.cli_io import check_output
        if args.input:
            check_output(args.input, args.screenshot)
        return run_offscreen("screenshot", args)
    if not _desktop_candidate():
        return 0
    try:
        if _qt_worker("probe", timeout=8).returncode:
            return 0
    except (subprocess.TimeoutExpired, OSError):
        return 0
    from orcaview.gui.main_window import launch
    if shell_open:
        from PySide6.QtCore import QTimer

        def open_file(window):
            QTimer.singleShot(0, window, lambda: window.open_file_path(args.input))

        return launch(configure=open_file)
    return launch(configure=lambda window: _configure_window(window, args))


def worker_main(argv):
    try:
        operation, = argv
        args = argparse.Namespace(**json.load(sys.stdin.buffer))
        windows_fonts = None
        if sys.platform == "win32" and operation != "probe":
            from PySide6.QtCore import QStandardPaths

            # The Windows offscreen backend discovers fonts in a directory.
            windows_fonts = os.environ.get("QT_QPA_FONTDIR") or QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.FontsLocation)
            os.environ["QT_QPA_FONTDIR"] = windows_fonts
        from PySide6.QtWidgets import QApplication
        app = QApplication(["OrcaView"])
        app.setApplicationName("OrcaView")
        if operation == "probe":
            return 0 if app.primaryScreen() else 1
        if app.platformName() != "offscreen":
            raise ValueError("The Qt offscreen platform is unavailable")
        if windows_fonts:
            from PySide6.QtGui import QFontDatabase

            # Qt 6.8 scans TTF and OTF, but many Windows CJK fonts are collections.
            for collection in Path(windows_fonts).glob("*.ttc"):
                QFontDatabase.addApplicationFont(str(collection))
        if operation == "screenshot":
            from orcaview.gui.main_window import launch
            return launch(args.screenshot, configure=lambda window: _configure_window(window, args))
        from orcaview.gui.language_settings import load_interface_language
        from orcaview.gui.typography import interface_font
        app.setFont(interface_font(load_interface_language(app)))
        if operation == "structure":
            _render_structure(args)
        elif operation == "vibration":
            _render_vibration(args)
        elif operation == "curve":
            from orcaview.cli_curve import render_curve
            render_curve(args)
        elif operation == "orbital":
            from orcaview.cli_orbital_view import render_orbital
            render_orbital(args)
        elif operation == "spectrum":
            from orcaview.cli_spectrum import render_spectrum_image
            render_spectrum_image(args)
        else:
            raise ValueError("Unknown image operation")
        return 0
    except (ImportError, OSError, ValueError) as exc:
        message = str(exc)
        if isinstance(exc, ImportError):
            message = f"The Qt renderer could not be loaded ({exc}). Install OrcaView's gui extra or a desktop package."
        sys.stdout.buffer.write(message.encode("utf-8", "replace"))
        return 2


if __name__ == "__main__":
    raise SystemExit(worker_main(sys.argv[1:]))
