"""Check registry integration and Explorer's launch command on a disposable Windows runner."""

import argparse
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from check_cli import _verify_digest
from check_release_extensions import open_package


CLASSES = r"Software\Classes"
REGISTERED = r"Software\RegisteredApplications"
APP = r"Software\OrcaView"
PROG_ID = "OrcaView.MolecularData"
APPLICATION = CLASSES + r"\Applications\OrcaView.exe"
USER_CHOICE = r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.xyz\UserChoice"


def _query(registry, path, name):
    with registry.OpenKey(registry.HKEY_CURRENT_USER, path) as key:
        return registry.QueryValueEx(key, name)[0]


def _exists(registry, path):
    try:
        with registry.OpenKey(registry.HKEY_CURRENT_USER, path):
            return True
    except FileNotFoundError:
        return False


def _delete_tree(registry, path):
    try:
        with registry.OpenKey(registry.HKEY_CURRENT_USER, path) as key:
            children = [registry.EnumKey(key, i) for i in range(registry.QueryInfoKey(key)[0])]
        for name in children:
            _delete_tree(registry, path + "\\" + name)
        registry.DeleteKey(registry.HKEY_CURRENT_USER, path)
    except FileNotFoundError:
        pass


def _delete_value(registry, path, name):
    try:
        with registry.OpenKey(registry.HKEY_CURRENT_USER, path, 0, registry.KEY_SET_VALUE) as key:
            registry.DeleteValue(key, name)
    except FileNotFoundError:
        pass


def _user_choice(registry):
    try:
        with registry.OpenKey(registry.HKEY_CURRENT_USER, USER_CHOICE) as key:
            return [registry.EnumValue(key, i) for i in range(registry.QueryInfoKey(key)[1])]
    except FileNotFoundError:
        return []


@contextmanager
def _clean_registration(registry, extensions):
    owned_keys = (APP, APPLICATION, f"{CLASSES}\\{PROG_ID}")
    assert not any(_exists(registry, path) for path in owned_keys), "Use a clean Windows test account."
    try:
        _query(registry, REGISTERED, "OrcaView")
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("An OrcaView application is already registered in this test account.")
    hints = tuple(f"{CLASSES}\\{ext}\\OpenWithProgids" for ext in extensions)
    original_choice = _user_choice(registry)
    try:
        yield
    finally:
        _delete_value(registry, REGISTERED, "OrcaView")
        for path in hints:
            _delete_value(registry, path, PROG_ID)
        for path in owned_keys:
            _delete_tree(registry, path)
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
        assert _user_choice(registry) == original_choice


def _wait_for_opened_file(command, path, env):
    user = ctypes.WinDLL("user32")
    enum_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = (enum_callback, wintypes.LPARAM)
    user.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    user.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    name = path.stem + " · OrcaView "
    window = None

    @enum_callback
    def find_title(handle, _):
        nonlocal window
        title = ctypes.create_unicode_buffer(512)
        user.GetWindowTextW(handle, title, len(title))
        if title.value.startswith(name):
            window = handle
            return False
        return True

    env = dict(env)
    env.pop("ORCAVIEW_HEADLESS", None)
    env["QT_QPA_PLATFORM"] = "windows"
    line = command.replace('"%1"', subprocess.list2cmdline([str(path)]))
    process = subprocess.Popen(line, env=env, cwd=path.parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 90
        while process.poll() is None and time.monotonic() < deadline:
            user.EnumWindows(find_title, 0)
            if window:
                user.PostMessageW(window, 0x0010, 0, 0)  # WM_CLOSE
                stdout, stderr = process.communicate(timeout=15)
                assert process.returncode == 0, (stdout, stderr)
                return
            time.sleep(.2)
        diagnostics = process.communicate() if process.poll() is not None else ()
        raise AssertionError(("The shell command did not open the named XYZ window.", diagnostics))
    finally:
        if process.poll() is None:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=15)
            process.wait(timeout=15)


def check(assets, version):
    import winreg

    _verify_digest(assets, version)
    with TemporaryDirectory(prefix="orcaview-associations-") as tmp:
        work = Path(tmp).resolve()
        with open_package(assets, "OrcaView-" + version, work) as (launcher, examples):
            env = dict(os.environ, ORCAVIEW_CONFIG_DIR=str(work / "prefs"), ORCAVIEW_HEADLESS="1")

            def report(*options):
                return json.loads(subprocess.check_output(
                    [launcher, "settings", "file-associations", *options], env=env, cwd=work, timeout=120))

            initial = report()
            assert not initial["registered"] and Path(initial["launcher"]) == launcher
            extensions = initial["extensions"]
            assert {".xyz", ".pdb", ".rdkitjson", ".mmcif"} <= set(extensions) and ".json" not in extensions
            with _clean_registration(winreg, extensions):
                assert report("--register")["registered"] and report()["registered"]
                capabilities = _query(winreg, REGISTERED, "OrcaView")
                for ext in extensions:
                    assert _query(winreg, capabilities + r"\FileAssociations", ext) == PROG_ID
                    assert _query(winreg, f"{CLASSES}\\{ext}\\OpenWithProgids", PROG_ID) is None
                command = _query(winreg, f"{CLASSES}\\{PROG_ID}" + r"\shell\open\command", "")
                assert command == f'"{launcher}" gui --shell-open -- "%1"'
                source = work / "分子 molecule (test).xyz"
                source.write_bytes((examples / "water.xyz").read_bytes())
                _wait_for_opened_file(command, source, env)
            assert not report()["registered"]
            print("Verified packaged per-user Windows registration and opening an XYZ path with spaces and Unicode.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("tag")
    args = parser.parse_args()
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        parser.error("Run this integration check on a disposable native Windows GitHub Actions runner.")
    check(args.assets.resolve(), args.tag.removeprefix("v"))
