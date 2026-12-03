"""File equivalents of copying and pasting a bonded component in Design."""

from pathlib import Path
import sys

from orcaview.application.polymer_sketch import sketch_annotations
from orcaview.application.project import save_project
from orcaview.application.session import Session
from orcaview.cli_io import check_output, load_session, write_text
from orcaview.core.models import Molecule
from orcaview.core.polymer_backbone import topology_roles
from orcaview.editing import EditorService, GeometryEditCommand, SetElectronicState
from orcaview.editing.fragments import decode_fragment, encode_fragment, selected_fragment


def register_fragments(sub):
    parser = sub.add_parser("fragment", help="Transfer a bonded molecule as OrcaView fragment JSON")
    commands = parser.add_subparsers(dest="fragment_action", required=True)
    export = commands.add_parser("export", help="Copy a connected molecule including its bonds and sketch")
    export.add_argument("input", type=Path)
    export.add_argument("output", help="Fragment JSON filename, or - for standard output")
    export.add_argument("--atoms", nargs="+", required=True, help="One-based atom rows or stable IDs in one component")
    export.add_argument("--finite", action="store_true")
    export.set_defaults(handler=_export)
    paste = commands.add_parser("import", help="Insert a fragment into a new or existing project")
    paste.add_argument("fragment", help="Fragment JSON filename, or - for standard input")
    paste.add_argument("output", type=Path, help="Destination OrcaView project")
    paste.add_argument("--into", type=Path, help="Start from this structure or project (default: empty design)")
    paste.add_argument("--finite", action="store_true")
    paste.add_argument("--charge", type=int, help="Set the total charge after pasting")
    paste.add_argument("--multiplicity", type=int, help="Set the spin multiplicity after pasting")
    paste.set_defaults(handler=_import)


def _export(args):
    check_output(args.input, args.output)
    document = load_session(args.input, finite=args.finite).document
    head = document.head
    selected = [int(ref) - 1 if ref.isdecimal() else head.index_of(ref) for ref in args.atoms]
    roles, links = sketch_annotations(document, head)
    fragment = selected_fragment(head, selected, roles or topology_roles(head.molecule), links)
    write_text(args.output, encode_fragment(fragment).decode("utf-8") + "\n")
    return 0


def load_fragment(path):
    return decode_fragment(sys.stdin.read() if str(path) == "-" else Path(path).read_bytes())


def _import(args):
    if args.fragment != "-":
        check_output(args.fragment, args.output)
    if args.into and args.into.suffix.lower() != ".json":
        check_output(args.into, args.output)
    session = load_session(args.into, finite=args.finite) if args.into else Session(Molecule("New molecule", ()))
    editor = EditorService(session.document)
    editor.commit(editor.preview(GeometryEditCommand(editor.expected, load_fragment(args.fragment))))
    if args.charge is not None or args.multiplicity is not None:
        mol = editor.document.head.molecule
        state = SetElectronicState(mol.charge if args.charge is None else args.charge,
                                   mol.multiplicity if args.multiplicity is None else args.multiplicity)
        editor.commit(editor.preview(GeometryEditCommand(editor.expected, state)))
    save_project(session, args.output)
    return 0
