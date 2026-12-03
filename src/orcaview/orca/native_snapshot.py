"""Freeze an independently authored single-job ORCA deck and its explicit file dependencies."""

from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
from typing import ClassVar, Tuple

from orcaview import ORCA_INPUT_TARGET
from orcaview.core._validation import Versioned
from orcaview.core.provenance import ArtifactRef
from orcaview.orca._input_files import _validate_destination, validate_main_input_path


@dataclass(frozen=True)
class NativeCompanion:
    relative_path: str
    content: bytes = field(repr=False)
    role: ClassVar[str] = "native_companion"
    sha256: str = field(init=False)

    def __post_init__(self):
        _validate_destination(self.relative_path, "")
        if self.relative_path.endswith(".") or not isinstance(self.content, bytes):
            raise ValueError("A native companion requires a portable filename and immutable bytes.")
        object.__setattr__(self, "sha256", sha256(self.content).hexdigest())


def _deck_settings(text, companions):
    text = "\n".join(line.partition("#")[0] for line in text.splitlines())
    if not text.strip() or "\x00" in text:
        raise ValueError("The native ORCA deck must contain text.")
    if re.search(r"(?im)^\s*(?:%compound\b|\$new_job\b|%include\b)", text):
        raise ValueError("Select a single static job. Compound scripts, $new_job and includes require separate runs.")
    if re.search(r"""(?:^|[\s"'=])(?:[A-Za-z]:|[\\/]|~[\\/])|(?:^|[\s"'=\\/])\.\.[\\/]""", text, re.M):
        raise ValueError("Use portable companion basenames inside the native deck.")
    for line in text.splitlines():
        tokens = re.findall(r'"[^"]*"|\S+', line.strip())
        for i, token in enumerate(tokens):
            key = token.lower().lstrip("%")
            if key in ("xyzfile", "pdbfile") and i == 1 and tokens[0] == "*":
                name = tokens[i+3] if i+3 < len(tokens) else ""
            elif key in ("moinp", "pointcharges", "inhessname", "end_xyzfile", "neb_end_xyzfile",
                          "neb_ts_xyzfile", "neb_trjfile"):
                name = tokens[i+1] if i+1 < len(tokens) else ""
            else:
                continue
            name = name.strip('"')
            if name not in companions:
                raise ValueError(f"Native input references {name!r}. Supply that basename using --companion.")
    routes = " ".join(line for line in text.splitlines() if line.lstrip().startswith("!"))
    cores = [1, *(int(n) for n in re.findall(r"\bPAL(\d+)\b", routes, re.I))]
    memory = [] if re.search(r"(?im)^\s*%maxcore\b", text) else [4096]  # ORCA 6.1 default, MB per process.
    for key, values in (("nprocs", cores), ("maxcore", memory)):
        for match in re.finditer(rf"(?i)\b{key}\b", text):
            value = re.match(r"[ \t]+(?:=[ \t]*)?([0-9]+)(?=[\s;]|$)", text[match.end():])
            if value is None or int(value[1]) < 1:
                raise ValueError(f"Native {key} must be a positive integer literal.")
            values.append(int(value[1]))
    return max(cores), max(memory)


@dataclass(frozen=True)
class NativeInputSnapshot(Versioned):
    main_input_path: str
    input_bytes: bytes = field(repr=False)
    source: ArtifactRef
    companions: Tuple[NativeCompanion, ...] = ()
    echo: tuple = ()
    encoding: ClassVar[str] = "utf-8"
    target_orca_version: ClassVar[str] = ORCA_INPUT_TARGET
    input_sha256: str = field(init=False)
    content_digest: str = field(init=False)
    snapshot_digest: str = field(init=False)
    requested_processes: int = field(init=False)
    maxcore_mb: int = field(init=False)

    def __post_init__(self):
        validate_main_input_path(self.main_input_path)
        if not isinstance(self.input_bytes, bytes) or not isinstance(self.source, ArtifactRef):
            raise ValueError("A native deck requires immutable input bytes and their source.")
        if (not isinstance(self.echo, tuple) or self.echo and
                (len(self.echo) != 2 or not isinstance(self.echo[0], str)
                 or type(self.echo[1]) is not int or self.echo[1] < 1)):
            raise ValueError("An echoed native deck requires its job label and input line.")
        if not isinstance(self.companions, tuple) or any(not isinstance(f, NativeCompanion) for f in self.companions):
            raise ValueError("A native deck requires a frozen companion file manifest.")
        names = [f.relative_path for f in self.companions]
        if len({name.casefold() for name in (self.main_input_path, *names)}) != 1 + len(names):
            raise ValueError("The native input or companion filenames conflict.")
        cores, memory = _deck_settings(self.input_bytes.decode("utf-8-sig"), names)
        input_hash = sha256(self.input_bytes).hexdigest()
        files = sorted([(self.main_input_path, input_hash), *((f.relative_path, f.sha256) for f in self.companions)])
        digest = sha256(json.dumps(files, ensure_ascii=True).encode("ascii")).hexdigest()
        identity = ("native-v1", self.target_orca_version, self.source.sha256, self.echo, digest)
        source_digest = sha256(json.dumps(identity, ensure_ascii=True).encode("ascii"))
        for key, value in (("input_sha256", input_hash), ("requested_processes", cores), ("maxcore_mb", memory),
                           ("content_digest", digest), ("snapshot_digest", source_digest.hexdigest())):
            object.__setattr__(self, key, value)

    @property
    def estimated_maxcore_mb(self):
        return self.requested_processes * self.maxcore_mb
