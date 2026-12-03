"""Cooperative control of foreground CLI attempts without signaling a recorded PID."""

from contextlib import contextmanager
import errno
import os
from pathlib import Path
import stat

from ._journal import recover_attempts


def _lock(stream):
    stream.seek(0)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            return False
        raise
    return True


def _requested(stream):
    stream.seek(1)
    return stream.read(1) == b"C"


@contextmanager
def control_attempt(root, attempt_id):
    """Hold byte zero for the supervisor's lifetime, use byte one for requests."""
    path = root / (".control-" + attempt_id)
    root.mkdir(parents=True, exist_ok=True)
    with path.open("x+b", buffering=0) as stream:
        stream.write(b"00")
        if not _lock(stream):
            raise OSError("Could not reserve CLI attempt control.")
        try:
            yield lambda: _requested(stream)
        finally:
            stream.close()
            try:
                path.unlink()
            except PermissionError:
                # An overlapping Windows status reader can briefly hold the file.
                # Its released OS lock still distinguishes it from a live owner.
                pass


def _live(root, attempt_id, cancel):
    path = root / (".control-" + attempt_id)
    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            return None
        with path.open("r+b", buffering=0) as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())) or _lock(stream):
                return None
            if cancel:
                stream.seek(1)
                stream.write(b"C")
            return "cancelling" if _requested(stream) else "running"
    except FileNotFoundError:
        return None


def _regular_entry(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return None
    return info


def _artifacts(directory):
    files = []
    for parent, dirs, names in os.walk(directory):
        dirs[:] = sorted(name for name in dirs if _regular_entry(Path(parent, name)))
        for name in sorted(names):
            path = Path(parent, name)
            info = _regular_entry(path)
            if info is not None and stat.S_ISREG(info.st_mode):
                files.append({"path": path.relative_to(directory).as_posix(), "size_bytes": info.st_size})
    return files


def attempt_reports(root, selected=None, *, cancel=False, artifacts=False):
    reports = []
    for report in recover_attempts(root):
        attempt_id = report["attempt_id"]
        if selected is not None and selected != attempt_id:
            continue
        active = report["recorded_state"] in ("preparing", "running", "cancelling")
        live = _live(root, attempt_id, cancel) if active else None
        if cancel and live is None:
            raise ValueError("This attempt has no active CLI supervisor.")
        if live is not None:
            report["state"] = "cancelling" if live == "cancelling" else report["recorded_state"]
        if artifacts:
            report["artifacts"] = _artifacts(Path(report["directory"]))
        reports.append(report)
    if selected is not None and not reports:
        raise ValueError("Unknown attempt ID: " + selected)
    return reports
