"""Check the per-user association contract without changing live Windows defaults."""

from contextlib import ExitStack, nullcontext, redirect_stdout
from io import StringIO
import json
from pathlib import PureWindowsPath
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from orcaview import cli
from orcaview.application import windows_associations as associations


class MemoryRegistry:
    HKEY_CURRENT_USER = object()
    KEY_SET_VALUE = 2
    REG_NONE = 0
    REG_SZ = 1

    def __init__(self):
        self.keys = {}

    def OpenKey(self, hive, path):
        assert hive is self.HKEY_CURRENT_USER
        if path not in self.keys:
            raise FileNotFoundError(path)
        return nullcontext(self.keys[path])

    def QueryValueEx(self, key, name):
        if name not in key:
            raise FileNotFoundError(name)
        return key[name]

    def CreateKeyEx(self, hive, path, *, access):
        assert hive is self.HKEY_CURRENT_USER and access == self.KEY_SET_VALUE
        return nullcontext(self.keys.setdefault(path, {}))

    def SetValueEx(self, key, name, reserved, kind, value):
        assert reserved == 0
        key[name] = value, kind


class WindowsAssociationTests(unittest.TestCase):
    def setUp(self):
        self.registry = MemoryRegistry()
        self.notify = Mock()
        self.launcher = PureWindowsPath(r"C:\Molecular Tools\分子\OrcaView.exe")
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.launcher_patch = stack.enter_context(patch.object(associations, "_launcher", return_value=self.launcher))
        stack.enter_context(patch.dict(sys.modules, winreg=self.registry))
        stack.enter_context(patch("ctypes.windll", SimpleNamespace(
            shell32=SimpleNamespace(SHChangeNotify=self.notify)), create=True))

    def test_register_does_not_overwrite_other_apps_or_user_choices(self):
        user_choice = r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.xyz\UserChoice"
        suffix = r"Software\Classes\.xyz"
        open_with = suffix + r"\OpenWithProgids"
        self.registry.keys.update({
            user_choice: {"ProgId": ("Other.Chemistry", 1), "Hash": ("existing-hash", 1)},
            suffix: {"": ("Other.Chemistry", 1)},
            open_with: {"Other.Chemistry": (b"", 0)},
        })
        previous = {key: values.copy() for key, values in self.registry.keys.items()}
        self.assertFalse(associations.file_associations()["registered"])
        self.assertEqual(self.registry.keys, previous)
        state = associations.file_associations(register=True)
        self.assertIn(".xyz", state["extensions"])
        self.assertIn(".rdkitjson", state["extensions"])
        self.assertIn(".mmcif", state["extensions"])
        self.assertNotIn(".json", state["extensions"])
        self.assertEqual(self.registry.keys[user_choice], previous[user_choice])
        self.assertEqual(self.registry.keys[suffix], previous[suffix])
        self.assertIn("Other.Chemistry", self.registry.keys[open_with])
        self.assertEqual(self.registry.keys[open_with]["OrcaView.MolecularData"], (None, 0))
        self.assertEqual(self.registry.keys[r"Software\RegisteredApplications"]["OrcaView"],
                         (r"Software\OrcaView\Capabilities", 1))
        self.assertEqual(self.registry.keys[r"Software\Classes\OrcaView.MolecularData\shell\open\command"][""],
                         (f'"{self.launcher}" gui --shell-open -- "%1"', 1))
        self.assertTrue(associations.file_associations()["registered"])
        self.notify.assert_called_once_with(0x08000000, 0, None, None)

    def test_moved_launcher_can_register_again(self):
        associations.file_associations(register=True)
        self.launcher_patch.return_value = PureWindowsPath(r"D:\Another folder\OrcaView.exe")
        self.assertFalse(associations.file_associations()["registered"])
        status = associations.file_associations(register=True)
        self.assertEqual(status["launcher"], str(self.launcher_patch.return_value))
        self.assertTrue(associations.file_associations()["registered"])

    def test_cli_open_settings_registers_first(self):
        def check_registration():
            self.assertTrue(associations.file_associations()["registered"])

        stdout = StringIO()
        with patch.object(associations, "_open_settings", side_effect=check_registration) as start, redirect_stdout(stdout):
            self.assertEqual(cli.main(["settings", "file-associations", "--open-settings"]), 0)
        start.assert_called_once_with()
        self.assertTrue(json.loads(stdout.getvalue())["settings_opened"])

    def test_settings_uri_uses_windows_11_deep_link_with_fallback(self):
        self.assertEqual(associations._default_apps_uri(19045), "ms-settings:defaultapps")
        with patch.object(sys, "getwindowsversion", return_value=SimpleNamespace(build=22631), create=True):
            with patch.object(associations.os, "startfile", side_effect=[OSError(), None], create=True) as start:
                associations._open_settings()
        self.assertEqual([call.args[0] for call in start.call_args_list],
                         ["ms-settings:defaultapps?registeredAppUser=OrcaView", "ms-settings:defaultapps"])
