"""Bounded HTTP transport for the RCSB archive client."""

from concurrent.futures import CancelledError
from http.client import HTTPException
import json
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from orcaview.application.update_tls import tls_context


_TIMEOUT = 12
_DEADLINE = 24
_CHUNK_BYTES = 256 * 1024
_MAX_JSON = 2 * 1024 * 1024


class PdbNotFound(ValueError):
    """RCSB does not provide the requested entry or file."""


def _check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise CancelledError()


def request(url, *, max_bytes, cancel=None):
    query = Request(url, headers={"User-Agent": "OrcaView", "Accept-Encoding": "identity"})
    _check_cancel(cancel)
    deadline = monotonic() + _DEADLINE
    try:
        with urlopen(query, timeout=_TIMEOUT, context=tls_context()) as response:
            expected = getattr(response, "length", None)
            if expected is not None and expected > max_bytes:
                raise ValueError("The RCSB PDB response exceeds the download size limit.")
            size = 0
            chunks = []
            read = getattr(response, "read1", response.read)
            while True:
                _check_cancel(cancel)
                if monotonic() > deadline:
                    raise ValueError("The RCSB PDB request timed out.")
                chunk = read(min(_CHUNK_BYTES, max_bytes - size + 1))
                if not chunk:
                    if expected is not None and size != expected:
                        raise ValueError("The RCSB PDB response was incomplete.")
                    return b"".join(chunks)
                size += len(chunk)
                if size > max_bytes:
                    raise ValueError("The RCSB PDB response exceeds the download size limit.")
                chunks.append(chunk)
    except HTTPError as exc:
        if exc.code == 404:
            raise PdbNotFound("RCSB PDB does not provide the requested entry or file.") from exc
        raise ValueError(f"RCSB PDB returned HTTP {exc.code}.") from exc
    except (URLError, OSError, HTTPException) as exc:
        raise ValueError("Could not read the RCSB PDB response. Check the connection and try again.") from exc


def request_json(url, parameters=None, *, allow_empty=False, cancel=None):
    if parameters:
        url += "?" + urlencode(parameters)
    raw = request(url, max_bytes=_MAX_JSON, cancel=cancel)
    if allow_empty and not raw:
        return {}
    try:
        data = json.loads(raw)
    except (UnicodeError, ValueError) as exc:
        raise ValueError("RCSB PDB returned invalid JSON.") from exc
    if not isinstance(data, dict) or data.get("errors"):
        raise ValueError("RCSB PDB returned invalid metadata.")
    return data
