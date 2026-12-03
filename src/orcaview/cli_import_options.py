"""Options shared by commands that start from molecular structure files."""

from argparse import BooleanOptionalAction


def add_rdkit_options(parser):
    parser.add_argument("--rdkit-record", type=int, metavar="NUMBER",
                        help="Open a one-based molecule from an RDKit JSON file (default: 1)")
    parser.add_argument("--optimize-3d", action=BooleanOptionalAction, default=None,
                        help="Optimize an RDKit structure with Open Babel while opening it")


def rdkit_options(args):
    return {name: value for name in ("rdkit_record", "optimize_3d")
            if (value := getattr(args, name, None)) is not None}
