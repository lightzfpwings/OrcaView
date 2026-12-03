"""Pin directories and input files against replacement during Windows attempt staging."""

from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
import msvcrt
import os
import stat
import _winapi


class _Attributes(C.Structure):
    _fields_ = [("flags", W.DWORD), ("tag", W.DWORD)]


_attributes = C.WinDLL("kernel32", use_last_error=True).GetFileInformationByHandleEx
_attributes.argtypes = W.HANDLE, C.c_int, W.LPVOID, W.DWORD
_attributes.restype = W.BOOL


@contextmanager
def pinned(path, *, directory):
    # FILE_SHARE_READ excludes rename/deletion and reparse-point changes while
    # path-based operations take place under this already-open directory.
    access = 0x80 if directory else 0x80000000
    flags = 0x00200000 | (0x02000000 if directory else 0)  # OPEN_REPARSE_POINT, BACKUP_SEMANTICS
    handle = _winapi.CreateFile(str(path), access, 1, 0, 3, flags, 0)
    try:
        info = _Attributes()
        if not _attributes(handle, 9, C.byref(info), C.sizeof(info)):  # FileAttributeTagInfo
            raise C.WinError(C.get_last_error())
        if info.flags & stat.FILE_ATTRIBUTE_REPARSE_POINT or bool(info.flags & stat.FILE_ATTRIBUTE_DIRECTORY) != directory:
            raise ValueError(f"Unexpected linked or non-regular attempt path: {path}")
        if directory:
            yield path
        else:
            fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
            handle = None  # CRT descriptor now owns the underlying handle.
            with os.fdopen(fd, "rb") as stream:
                yield stream
    finally:
        if handle is not None:
            _winapi.CloseHandle(handle)
