"""Dispatch OrcaView commands without importing unrelated workflows."""

import argparse
from functools import partial
from importlib import import_module
import sys

from orcaview import __version__


_COMMANDS = (
    ("manual", "Look up an ORCA 6.1.1 manual section and its PDF page", "cli_catalog:register_manual"),
    ("methods", "List methods or show available basis sets and approximations for a method", "cli_catalog:register_methods"),
    ("gui", "Start the desktop application (requires the optional GUI dependencies)", "cli_render"),
    ("resources", "Show new-job defaults and the recommendation for this host in JSON", "cli_catalog:register_resources"),
    ("preview", "Generate ORCA input from a structure or saved project", "cli_project"),
    ("project", "Import, create, configure or convert a project (or export XYZ)", "cli_project"),
    ("migrate", "Migrate a schema 1 project to a new side-by-side project", "cli_project"),
    ("native-input", "Read or write independent UTF-8 ORCA input, preserving exact line endings", "cli_project"),
    ("run", "Execute a frozen input with an explicitly selected local ORCA", "cli_project"),
    ("attempts", "Read recorded execution statuses from a local workspace", "cli_project"),
    ("fragment", "Transfer a bonded molecule as OrcaView fragment JSON", "cli_design"),
    ("design", "Inspect or edit a structure with a sequence of JSON operations", "cli_design"),
    ("pdb", "Search RCSB PDB and download deposited PDB or DNA coordinates", "cli_pdb"),
    ("results", "Inspect result history, geometry, datasets and source evidence", "cli_results"),
    ("curve", "Export an optimization, IRC or NEB energy curve", "cli_results"),
    ("spectrum", "List spectra or export a printed table, sticks, sampled curve or image", "cli_results"),
    ("render", "Export a structure image in the background (PNG, JPG, BMP, PDF)", "cli_render"),
    ("vibration", "Export a printed ORCA vibrational mode to animated GIF or MP4", "cli_render"),
    ("settings", "Read or set persistent desktop and CLI preferences", "cli_settings"),
    ("update", "Check for or install an official OrcaView update", "cli_update"),
    ("wavefunction", "Compute localization fields, atomic populations and natural bond orbitals", "cli_wavefunction"),
    ("inspect", "Read a single-job output summary without running ORCA", "cli_catalog:register_inspect"),
)


class _CommandParser(argparse.ArgumentParser):
    configure = None

    def parse_known_args(self, args=None, namespace=None):
        if self.configure is not None:
            self.configure()
        return super().parse_known_args(args, namespace)


def _configure_group(target, commands):
    module, _, register = target.partition(":")
    configure = getattr(import_module(f"orcaview.{module}"), register or "register")
    configure(commands.__getitem__)
    for command in commands.values():
        command.configure = None


def _parser():
    parser = argparse.ArgumentParser(prog="orcaview", description="OrcaView · ORCA molecular workbench")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", parser_class=_CommandParser)
    groups = {}
    for name, description, target in _COMMANDS:
        groups.setdefault(target, {})[name] = sub.add_parser(name, help=description)
    for target, commands in groups.items():
        configure = partial(_configure_group, target, commands)
        for command in commands.values():
            command.configure = configure
    return parser


def main(argv=None) -> int:
    # Preserve CSV line endings and Unicode labels in Unix and Windows pipelines.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8", newline="")
    if hasattr(sys.stdin, "reconfigure") and not sys.stdin.isatty() and (sys.stdin.encoding or "").lower() != "utf-8":
        sys.stdin.reconfigure(encoding="utf-8")
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if hasattr(args, "handler"):
            return args.handler(args)
        parser.print_help()
        return 0
    except (ValueError, OSError) as exc:
        print(f"OrcaView: {exc}", file=sys.stderr)
        return 2
