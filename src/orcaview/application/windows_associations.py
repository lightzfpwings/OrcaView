"""Advertise the Windows portable launcher as a per-user file handler."""

import os
import sys
from urllib.parse import quote


# Windows assigns defaults per final suffix. Avoid generic .json, .inp, .log,
# and .out, which other tools use for unrelated documents.
EXTENSIONS = (
    ".xyz", ".extxyz", ".allxyz", ".trj", ".mol", ".mol2", ".sdf", ".sd",
    ".pdb", ".ent", ".cif", ".mmcif", ".smi", ".smiles", ".cml", ".cube",
    ".cub", ".gbw", ".molden", ".mold", ".rdkit", ".rdjson", ".rdkitjson",
    ".commonchem",
)
_APP_NAME = "OrcaView"
_PROG_ID = "OrcaView.MolecularData"
_CLASSES = r"Software\Classes"
_CAPABILITIES = r"Software\OrcaView\Capabilities"
_REGISTERED = r"Software\RegisteredApplications"
_DEFAULT_APPS = "ms-settings:defaultapps"


def _launcher():
    if sys.platform != "win32":
        raise ValueError("File association settings are available on Windows.")
    from orcaview.application.portable_replace import current_portable_installation

    installation = current_portable_installation()
    if installation is None:
        raise ValueError("Open OrcaView.exe from the extracted Windows portable package first.")
    return installation / "OrcaView.exe"


def _entries(launcher, registry):
    """Build only named or application-owned entries under HKCU."""
    string = registry.REG_SZ
    command = f'"{launcher}" gui --shell-open -- "%1"'
    icon = f'"{launcher}",0'
    application = _CLASSES + r"\Applications\OrcaView.exe"
    file_type = _CLASSES + "\\" + _PROG_ID
    entries = {
        file_type: [("", "OrcaView molecular data", string)],
        file_type + r"\DefaultIcon": [("", icon, string)],
        file_type + r"\shell\open\command": [("", command, string)],
        application: [("FriendlyAppName", _APP_NAME, string)],
        application + r"\DefaultIcon": [("", icon, string)],
        application + r"\shell\open\command": [("", command, string)],
        application + r"\SupportedTypes": [(ext, "", string) for ext in EXTENSIONS],
        _CAPABILITIES: [
            ("ApplicationName", _APP_NAME, string),
            ("ApplicationDescription", "View molecular structures and ORCA calculation data.", string),
            ("ApplicationIcon", icon, string),
        ],
        _CAPABILITIES + r"\FileAssociations": [(ext, _PROG_ID, string) for ext in EXTENSIONS],
    }
    for ext in EXTENSIONS:
        # winreg reads a zero-length REG_NONE as None.
        entries[f"{_CLASSES}\\{ext}\\OpenWithProgids"] = [(_PROG_ID, None, registry.REG_NONE)]
    # Advertise the application after its handlers and capabilities are ready.
    entries[_REGISTERED] = [(_APP_NAME, _CAPABILITIES, string)]
    return entries


def _read_registration(registry, entries):
    try:
        for path, values in entries.items():
            with registry.OpenKey(registry.HKEY_CURRENT_USER, path) as key:
                if any(registry.QueryValueEx(key, name) != (value, kind) for name, value, kind in values):
                    return False
    except FileNotFoundError:
        return False
    return True


def _write_registration(registry, entries):
    for path, values in entries.items():
        with registry.CreateKeyEx(registry.HKEY_CURRENT_USER, path, access=registry.KEY_SET_VALUE) as key:
            for name, value, kind in values:
                registry.SetValueEx(key, name, 0, kind, value)
    from ctypes import windll

    # SHCNE_ASSOCCHANGED invalidates cached handlers and type icons.
    windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


def _default_apps_uri(build):
    if build >= 22000:  # Windows 11 supports a per-user application deep link.
        return _DEFAULT_APPS + "?registeredAppUser=" + quote(_APP_NAME, safe="")
    return _DEFAULT_APPS


def _open_settings():
    uri = _default_apps_uri(sys.getwindowsversion().build)
    try:
        os.startfile(uri)
    except OSError:
        if uri == _DEFAULT_APPS:
            raise
        os.startfile(_DEFAULT_APPS)


def file_associations(*, register=False, open_settings=False):
    """Read, register, or let the user choose defaults in Windows Settings."""
    launcher = _launcher()
    import winreg

    entries = _entries(launcher, winreg)
    if register or open_settings:
        _write_registration(winreg, entries)
        if open_settings:
            _open_settings()
        registered = True
    else:
        registered = _read_registration(winreg, entries)
    return {"launcher": str(launcher), "extensions": EXTENSIONS,
            "registered": registered, "settings_opened": open_settings}
