"""Search deposited RCSB entries and download their original coordinate files."""

from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
from typing import Optional

from orcaview.core.provenance import ArtifactRef
from orcaview.io._pdb_archive_http import PdbNotFound, request, request_json
from orcaview.io.atomic_file import write_bytes


_SEARCH = "https://search.rcsb.org/rcsbsearch/v2/query"
_GRAPHQL = "https://data.rcsb.org/graphql"
_ENTRY = "https://data.rcsb.org/rest/v1/core/entry/"
_FILES = "https://files.rcsb.org/download/"
_SHORT_ID = re.compile(r"[1-9][A-Z0-9]{3}", re.ASCII)
_EXTENDED_ID = re.compile(r"PDB_[A-Z0-9]{8}", re.ASCII)
_PDB_HEADER = re.compile(rb"(?m)^HEADER[^\r\n]{56}([1-9][A-Za-z0-9]{3})(?:\s|$)")
_CIF_HEADER = re.compile(rb"(?im)^data_(\S+)")
_MAX_COORDINATES = 64 * 1024 * 1024
PDB_FORMATS = {"pdb": ".pdb", "mmcif": ".cif"}


def normalize_accession(value):
    """Canonicalize a valid archive accession and its extended alias."""
    if not isinstance(value, str) or not value.strip().isascii():
        raise ValueError("Enter a four-character PDB ID or an extended pdb_ identifier.")
    identifier = value.strip().upper()
    if _SHORT_ID.fullmatch(identifier):
        return identifier
    if _EXTENDED_ID.fullmatch(identifier):
        if identifier.startswith("PDB_0000") and _SHORT_ID.fullmatch(identifier[8:]):
            return identifier[8:]
        return identifier
    raise ValueError("Enter a four-character PDB ID or an extended pdb_ identifier.")


@dataclass(frozen=True)
class PdbEntry:
    entry_id: str
    title: str
    methods: tuple[str, ...]
    resolution: Optional[float]
    dna_entities: int
    hybrid_entities: int


@dataclass(frozen=True)
class PdbDownload:
    entry_id: str
    format_id: str
    source: ArtifactRef
    raw: bytes = field(repr=False)

    @property
    def filename(self):
        return self.entry_id.lower() + (".mmcif" if self.format_id == "mmcif" else ".pdb")

    def save(self, path, *, overwrite=False):
        destination = Path(path).expanduser()
        extensions = (".pdb", ".ent") if self.format_id == "pdb" else (".mmcif", ".cif", ".mcif")
        if destination.suffix.lower() not in extensions:
            raise ValueError("Choose a filename ending in " + " or ".join(extensions) + ".")
        write_bytes(destination, self.raw, overwrite=overwrite)
        return destination


def _mapping(value):
    if not isinstance(value, dict):
        raise ValueError("RCSB PDB returned invalid metadata.")
    return value


def _array(value):
    if not isinstance(value, list):
        raise ValueError("RCSB PDB returned invalid metadata.")
    return value


def _entry_count(info, name):
    count = info.get(name)
    if count is None:
        return 0
    if type(count) is not int or count < 0:
        raise ValueError("RCSB PDB returned an invalid polymer count.")
    return count


def _entry_from_json(item):
    item = _mapping(item)
    identifier = item.get("rcsb_id")
    if not isinstance(identifier, str):
        raise ValueError("The RCSB PDB entry is missing an accession.")
    info = _mapping(item.get("rcsb_entry_info") or {})
    title = _mapping(item.get("struct") or {}).get("title")
    methods = (_mapping(section).get("method") for section in _array(item.get("exptl") or []))
    resolutions = [value for value in _array(info.get("resolution_combined") or [])
                   if type(value) in (int, float) and math.isfinite(value) and value > 0]
    return PdbEntry(normalize_accession(identifier), title if isinstance(title, str) else "",
                    tuple(method for method in methods if isinstance(method, str)),
                    min(resolutions, default=None), _entry_count(info, "polymer_entity_count_DNA"),
                    _entry_count(info, "polymer_entity_count_nucleic_acid_hybrid"))


def fetch_entry(accession, *, cancel=None):
    identifier = normalize_accession(accession)
    try:
        entry = _entry_from_json(request_json(_ENTRY + identifier, cancel=cancel))
    except PdbNotFound as exc:
        raise PdbNotFound("PDB entry not found: " + identifier) from exc
    if entry.entry_id != identifier:
        raise ValueError("The RCSB metadata does not match the requested PDB entry.")
    return entry


def _search_query(query, dna_only, limit):
    terms = []
    if query:
        terms.append({"type": "terminal", "service": "full_text", "parameters": {"value": query}})
    if dna_only:
        terms.append({"type": "terminal", "service": "text", "parameters": {
            "attribute": "rcsb_entry_info.polymer_entity_count_DNA", "operator": "greater", "value": 0}})
    if not terms:
        raise ValueError("Enter PDB search terms or select the DNA filter.")
    match = terms[0] if len(terms) == 1 else {"type": "group", "logical_operator": "and", "nodes": terms}
    options = {"paginate": {"start": 0, "rows": limit}, "results_content_type": ["experimental"]}
    if not query:
        options["sort"] = [{"sort_by": "rcsb_accession_info.initial_release_date", "direction": "desc"}]
    return {"query": match, "return_type": "entry", "request_options": options}


def search_entries(query, *, dna_only=False, limit=12, cancel=None):
    """Resolve an accession or search experimental entries by annotation text."""
    query = query.strip()
    if type(limit) is not int or not 1 <= limit <= 25 or len(query) > 200:
        raise ValueError("Choose 1–25 results and PDB search terms up to 200 characters.")
    try:
        identifier = normalize_accession(query)
    except ValueError:
        identifier = None
    if identifier:
        entry = fetch_entry(identifier, cancel=cancel)
        return (entry,) if not dna_only or entry.dna_entities else ()

    parameters = {"json": json.dumps(_search_query(query, dna_only, limit), separators=(",", ":"))}
    result = request_json(_SEARCH, parameters, allow_empty=True, cancel=cancel)
    hits = _array(result.get("result_set", []))
    if len(hits) > limit:
        raise ValueError("RCSB PDB returned an invalid search result.")
    identifiers = tuple(dict.fromkeys(normalize_accession(_mapping(hit).get("identifier")) for hit in hits))
    if not identifiers:
        return ()
    # Resolve the titles, experimental methods and DNA classification in one metadata call.
    batch = "query { entries(entry_ids: " + json.dumps(identifiers) + ") {"
    batch += """ rcsb_id struct { title } exptl { method }
                 rcsb_entry_info { resolution_combined polymer_entity_count_DNA
                                   polymer_entity_count_nucleic_acid_hybrid } } }"""
    metadata = request_json(_GRAPHQL, {"query": batch}, cancel=cancel)
    records = _array(_mapping(metadata.get("data")).get("entries"))
    entries = {entry.entry_id: entry for entry in map(_entry_from_json, records)}
    if not set(identifiers).issubset(entries):
        raise ValueError("RCSB PDB returned incomplete search metadata.")
    return tuple(entries[key] for key in identifiers if not dna_only or entries[key].dna_entities)


def _check_coordinates(raw, identifier, format_id):
    if format_id == "pdb":
        header = _PDB_HEADER.search(raw)
        coordinates = re.search(rb"(?m)^(?:ATOM  |HETATM)[^\r\n]{48}", raw)
    else:
        header = _CIF_HEADER.search(raw)
        coordinates = re.search(rb"(?im)^_atom_site\.Cartn_x\s", raw)
    if not header or not coordinates:
        raise ValueError("RCSB PDB returned an invalid coordinate file.")
    try:
        actual = normalize_accession(header.group(1).decode("ascii"))
    except (UnicodeError, ValueError) as exc:
        raise ValueError("The downloaded coordinate file does not identify the PDB entry.") from exc
    if actual != identifier:
        raise ValueError("The downloaded coordinate file does not match the requested PDB entry.")


def download_entry(accession, format_id="pdb", *, cancel=None):
    """Download original coordinates for an accession in legacy PDB or PDBx/mmCIF."""
    identifier = normalize_accession(accession)
    if format_id not in PDB_FORMATS:
        raise ValueError("Choose PDB or PDBx/mmCIF coordinates.")
    url = _FILES + identifier.lower() + PDB_FORMATS[format_id]
    try:
        raw = request(url, max_bytes=_MAX_COORDINATES, cancel=cancel)
    except PdbNotFound as exc:
        if format_id == "pdb":
            raise PdbNotFound(f"Legacy PDB coordinates are unavailable for {identifier}. Try PDBx/mmCIF.") from exc
        raise PdbNotFound("PDB entry not found: " + identifier) from exc
    _check_coordinates(raw, identifier, format_id)
    return PdbDownload(identifier, format_id, ArtifactRef.from_bytes(raw, format_id, url), raw)
