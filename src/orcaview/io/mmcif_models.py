"""Validate that a PDBx/mmCIF atom-site loop describes one conformation."""

import re


MULTIPLE_MODELS = "The file contains multiple molecules, models or data blocks. Select a single structure record."
_ALTERNATES = "This PDBx/mmCIF contains multiple positions for an atom. Select a single alternate conformation before opening."
_MODEL = "pdbx_pdb_model_num"
_ALT = "label_alt_id"
_IDENTITY = ("label_asym_id", "auth_asym_id", "label_seq_id", "auth_seq_id",
             "label_atom_id", "auth_atom_id", "pdbx_pdb_ins_code", "label_entity_id")
_MISSING = ("", ".", "?")
_TOKENS = re.compile(
    r"(?P<text>^;[^\r\n]*\r?\n.*?^;(?=\s|$))|(?P<comment>#[^\r\n]*)|"
    r"(?P<quote>['\"])(?P<quoted>[^\r\n]*?)(?P=quote)(?=\s|$)|(?P<bare>\S+)",
    re.M | re.S,
)


def _tokens(text):
    for match in _TOKENS.finditer(text):
        if match["comment"] is None:
            bare = match["bare"]
            yield (bare, True) if bare is not None else (match["quoted"] or match["text"] or "", False)


def _control(token):
    value, bare = token
    key = value.lower() if bare else ""
    return key.startswith(("_", "data_", "save_")) or key in ("loop_", "stop_", "global_")


def _model_number(value):
    try:
        result = int(value)
        if result < 1:
            raise ValueError
    except ValueError as exc:
        raise ValueError("Invalid deposited model number in PDBx/mmCIF.") from exc
    return result


def _site_key(row, indices):
    values = tuple(row[index] if index is not None and row[index] not in _MISSING else "" for index in indices)
    chain, auth_chain, sequence, auth_sequence, atom, auth_atom, _, _ = values
    if (chain or auth_chain) and (sequence or auth_sequence) and (atom or auth_atom):
        return values
    return None


def validate_atom_sites(text):
    """Reject separate models or repeated alternate atom sites before Open Babel."""
    lowered = text.lower()
    if not any("_atom_site." + column in lowered for column in (_MODEL, _ALT)):
        return
    tokens = _tokens(text)
    token = next(tokens, None)
    first_model = None
    alternates = set()
    while token is not None:
        if not token[1] or token[0].lower() != "loop_":
            token = next(tokens, None)
            continue
        tags = []
        token = next(tokens, None)
        while token is not None and token[1] and token[0].startswith("_"):
            tags.append(token[0].lower())
            token = next(tokens, None)
        columns = {name.removeprefix("_atom_site."): index for index, name in enumerate(tags)
                   if name.startswith("_atom_site.")}
        model_column, alt_column = columns.get(_MODEL), columns.get(_ALT)
        if model_column is None and alt_column is None:
            continue
        identity = tuple(columns.get(name) for name in _IDENTITY)
        row = []
        while token is not None and not _control(token):
            row.append(token[0])
            if len(row) == len(tags):
                if model_column is not None and row[model_column] not in _MISSING:
                    model = _model_number(row[model_column])
                    if first_model is None:
                        first_model = model
                    elif model != first_model:
                        raise ValueError(MULTIPLE_MODELS)
                if alt_column is not None and row[alt_column] not in _MISSING:
                    site = _site_key(row, identity)
                    if site is not None:
                        if site in alternates:
                            raise ValueError(_ALTERNATES)
                        alternates.add(site)
                row.clear()
            token = next(tokens, None)
        if row:
            raise ValueError("PDBx/mmCIF atom records do not match the declared columns.")
