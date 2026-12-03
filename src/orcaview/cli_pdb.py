"""Search the public PDB archive and save deposited coordinate files."""

from dataclasses import asdict
import json
from pathlib import Path


def register(parser_for):
    parser = parser_for("pdb")
    commands = parser.add_subparsers(dest="pdb_action", required=True)
    search = commands.add_parser("search", help="Find entries by keyword or accession")
    search.add_argument("query", nargs="?", default="", help="PDB accession or public metadata keyword")
    search.add_argument("--dna", action="store_true", help="Only include entries containing DNA")
    search.add_argument("--limit", type=int, default=12, help="Maximum number of entries")
    search.set_defaults(handler=_search)
    info = commands.add_parser("info", help="Read the title, methods and DNA metadata of a PDB entry")
    info.add_argument("accession")
    info.set_defaults(handler=_info)
    download = commands.add_parser("download", help="Save the deposited coordinate file unchanged")
    download.add_argument("accession")
    download.add_argument("--format", choices=("pdb", "mmcif"), default="pdb")
    download.add_argument("--dna", action="store_true", help="Require an entry containing DNA before downloading")
    download.add_argument("-o", "--output", type=Path, help="Local filename (default: archive ID and format suffix)")
    download.add_argument("--replace", action="store_true", help="Replace an existing coordinate file")
    download.set_defaults(handler=_download)


def _show(payload):
    print(json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2))
    return 0


def _search(args):
    from orcaview.io.pdb_archive import search_entries

    return _show([asdict(entry) for entry in search_entries(args.query, dna_only=args.dna, limit=args.limit)])


def _info(args):
    from orcaview.io.pdb_archive import fetch_entry

    return _show(asdict(fetch_entry(args.accession)))


def _download(args):
    from orcaview.io.pdb_archive import download_entry, fetch_entry

    if args.dna and not fetch_entry(args.accession).dna_entities:
        raise ValueError("This PDB entry has no deposited DNA coordinates.")
    coordinate = download_entry(args.accession, args.format)
    path = (args.output or Path(coordinate.filename)).expanduser().absolute()
    coordinate.save(path, overwrite=args.replace)
    return _show({"entry_id": coordinate.entry_id, "path": str(path), "source": asdict(coordinate.source)})
