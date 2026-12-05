"""GitHub downloads, atomic publication and safe portable installation."""

from dataclasses import replace
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import zipfile

from orcaview.application.update_download import (
    UpdateCancelled, UpdateDownloadError, download_update, install_portable, verify_download,
)
from orcaview.application.updates import UpdateAsset


VERSION = "0.1.0a99"


def package(suffix, data):
    name = f"OrcaView-{VERSION}-{suffix}"
    url = f"https://github.com/lightzfpwings/OrcaView/releases/download/v{VERSION}/{name}"
    return UpdateAsset(name, url, len(data), hashlib.sha256(data).hexdigest())


def windows_zip(extra=None):
    root = f"OrcaView-{VERSION}-Windows-x64"
    data = BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(root + "/OrcaView.exe", b"exe")
        if extra:
            archive.writestr(root + "/" + extra, b"unrelated")
    return data.getvalue()


def linux_tar(link="python3.13"):
    root = f"OrcaView-{VERSION}-Linux-x86_64"
    data = BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for filename in ("OrcaView", "python/bin/python3.13", "python/lib/python3.13/site-packages/orcaview/__init__.pyc"):
            entry = tarfile.TarInfo(root + "/" + filename)
            entry.mode = 0o755
            entry.size = len(b"contents")
            archive.addfile(entry, BytesIO(b"contents"))
        entry = tarfile.TarInfo(root + "/python/bin/python3")
        entry.type, entry.linkname = tarfile.SYMTYPE, link
        archive.addfile(entry)
    return data.getvalue()


class UpdateDownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def test_download_reports_progress_and_reuses_verified_file(self):
        data = b"OrcaView" * 90000
        asset = package("macOS-arm64.dmg", data)
        samples = []
        cached = []
        with patch("orcaview.application.update_download.open_update_url", return_value=BytesIO(data)) as transport:
            path = download_update(asset, self.work, progress=lambda n, total: samples.append((n, total)))
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(download_update(asset, self.work, progress=lambda n, total: cached.append(n)), path)
            self.assertEqual(transport.call_count, 1)
        self.assertEqual(samples[0], (0, len(data)))
        self.assertEqual(samples[-1], (len(data), len(data)))
        self.assertEqual((cached[0], cached[-1]), (0, len(data)))
        self.assertEqual(samples, sorted(samples))
        verify_download(asset, path)

    def test_integrity_errors_cancellation_and_remote_error_clean_up(self):
        data = b"OrcaView" * 90000
        asset = package("macOS-arm64.dmg", data)
        for broken in (data[:-1], data + b"x", data[::-1]):
            with self.subTest(size=len(broken)), patch(
                "orcaview.application.update_download.open_update_url", return_value=BytesIO(broken)
            ):
                with self.assertRaises(UpdateDownloadError):
                    download_update(asset, self.work)
                self.assertEqual(list(self.work.iterdir()), [])
        with patch("orcaview.application.update_download.open_update_url", return_value=BytesIO(data)):
            samples = []
            with self.assertRaises(UpdateCancelled):
                download_update(asset, self.work, progress=lambda n, total: samples.append(n),
                                cancelled=lambda: bool(samples and samples[-1] > 0))
        stream = BytesIO(b"Not found")
        for error in (TimeoutError(), HTTPError(asset.url, 404, "Not found", {}, None),
                      HTTPError(asset.url, 404, "Not found", {}, stream)):
            with self.subTest(error=error), patch("orcaview.application.update_download.open_update_url", side_effect=error):
                with self.assertRaises(UpdateDownloadError):
                    download_update(asset, self.work)
        self.assertTrue(stream.closed)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_refuses_invalid_asset_and_preserves_existing_different_file(self):
        asset = package("macOS-arm64.dmg", b"real")
        target = self.work / asset.name
        target.write_bytes(b"mine")
        with patch("orcaview.application.update_download.open_update_url") as transport:
            for invalid in (replace(asset, name="../bad"), replace(asset, url="http://example.org/?"),
                            replace(asset, sha256=""), asset):
                with self.assertRaises(UpdateDownloadError):
                    download_update(invalid, self.work)
            transport.assert_not_called()
        self.assertEqual(target.read_bytes(), b"mine")

    def install(self, suffix, data, **kwargs):
        asset = package(suffix, data)
        archive = self.work / asset.name
        archive.write_bytes(data)
        directory = self.work / "installs"
        return install_portable(asset, archive, directory, **kwargs)

    def test_zip_installs_beside_previous_version_and_preserves_existing_destinations(self):
        data = windows_zip()
        launcher = self.install("Windows-x64.zip", data)
        self.assertEqual(launcher.name, "OrcaView.exe")
        self.assertEqual(launcher.read_bytes(), b"exe")
        launcher.write_bytes(b"my file")
        with self.assertRaises(UpdateDownloadError):
            self.install("Windows-x64.zip", data)
        self.assertEqual(launcher.read_bytes(), b"my file")

    def test_windows_paths_cannot_escape_or_alias_the_installation(self):
        for name in ("../outside", "/relative", "C:/bad", "NUL.txt", "OrcaView.exe:bad"):
            with self.subTest(name=name), self.assertRaises(UpdateDownloadError):
                self.install("Windows-x64.zip", windows_zip(name))
            self.assertEqual(list((self.work / "installs").iterdir()), [])

    def test_zip_member_names_and_native_windows_separators(self):
        from orcaview.application.update_download import _member_path
        # ZipFile.writestr normalizes the native separator before writing on Windows.
        # Exercise the raw-name check directly and a canonical nested member through the installer.
        root = f"OrcaView-{VERSION}-Windows-x64"
        with self.assertRaises(UpdateDownloadError):
            _member_path(root + "/Examples\\extra.xyz", self.work, root)
        launcher = self.install("Windows-x64.zip", windows_zip("Examples/extra.xyz"))
        self.assertEqual((launcher.parent / "Examples/extra.xyz").read_bytes(), b"unrelated")

    @unittest.skipIf(os.name == "nt", "Linux bundle requires POSIX symlinks")
    def test_tar_preserves_python_alias_and_executable(self):
        launcher = self.install("Linux-x86_64.tar.gz", linux_tar())
        python = launcher.parent / "python" / "bin" / "python3"
        self.assertTrue(python.is_symlink())
        self.assertEqual(python.read_bytes(), b"contents")
        self.assertTrue(os.access(launcher, os.X_OK))

    @unittest.skipIf(os.name == "nt", "Linux bundle requires POSIX symlinks")
    def test_linux_update_replaces_the_entire_installation(self):
        launcher = self.install("Linux-x86_64.tar.gz", linux_tar())
        target = launcher.parent
        (target / "backup").mkdir()
        (target / "python" / "stale").write_text("old")
        self.assertEqual(self.install("Linux-x86_64.tar.gz", linux_tar()), launcher.resolve())
        self.assertEqual({p.name for p in target.iterdir()}, {"OrcaView", "python"})
        self.assertEqual({p.name for p in target.parent.iterdir()}, {target.name})
        self.assertTrue((target / "python/bin/python3").is_symlink())

    def test_tar_rejects_escaping_symlink(self):
        with self.assertRaises(UpdateDownloadError):
            self.install("Linux-x86_64.tar.gz", linux_tar("../../../../outside"))
        self.assertEqual(list((self.work / "installs").iterdir()), [])

    def test_install_rechecks_digest_and_cancellation_discards_staging(self):
        data = windows_zip()
        asset = package("Windows-x64.zip", data)
        archive = self.work / asset.name
        archive.write_bytes(data[::-1])
        directory = self.work / "installs"
        with self.assertRaisesRegex(UpdateDownloadError, "SHA-256"):
            install_portable(asset, archive, directory)
        archive.write_bytes(data)
        with self.assertRaises(UpdateCancelled):
            install_portable(asset, archive, directory,
                             cancelled=lambda: any(candidate.is_file() for candidate in directory.rglob("OrcaView.exe")))
        self.assertEqual(list(directory.iterdir()), [])


class PortableReplacementTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name).resolve()
        self.target = self.work / "自定义 软件"
        self.target.mkdir()
        self.init = Path("python/Lib/site-packages/orcaview/__init__.pyc")
        self.backup = self.target.with_name(self.target.name + ".previous")

    def bundle(self, version):
        content = {"OrcaView.exe": version.encode(), self.init.as_posix(): version.encode(),
                   "python/managed.dll": version.encode(), "示例/water.xyz": version.encode(),
                   "示例/imports/ethanol.mol": version.encode()}
        hashes = {p: hashlib.sha256(v).hexdigest() for p, v in content.items()}
        content["python/orcaview-files.json"] = json.dumps(hashes).encode()
        name = f"OrcaView-{version}-Windows-x64"
        data = BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for path, payload in content.items():
                archive.writestr(name + "/" + path, payload)
        binary = data.getvalue()
        dest = self.work / (name + ".zip")
        dest.write_bytes(binary)
        url = f"https://github.com/lightzfpwings/OrcaView/releases/download/v{version}/{dest.name}"
        return UpdateAsset(dest.name, url, len(binary), hashlib.sha256(binary).hexdigest()), dest

    def flat_bundle(self, version, change=None):
        files = {"LICENSE": b"license", "Examples/water.xyz": version.encode(),
                 "Examples/imports/ethanol.mol": version.encode()}
        hashes = {p: hashlib.sha256(v).hexdigest() for p, v in files.items()}
        info = {"format": "orcaview-windows-portable-v1", "version": version, "files": hashes}
        stock = BytesIO()
        with zipfile.ZipFile(stock, "w") as bundle:
            for name, data in files.items():
                bundle.writestr(name, data)
        exe = BytesIO()
        exe.write(b"MZ-test-launcher")
        with zipfile.ZipFile(exe, "a") as payload:
            payload.writestr("orcaview-windows.json", json.dumps(info))
            payload.writestr("python/orcaview-windows-stock.zip", stock.getvalue())
        files["OrcaView.exe"] = exe.getvalue()
        if change:
            change(files)
        dest = self.work / f"OrcaView-{version}-Windows-x64-portable.zip"
        with zipfile.ZipFile(dest, "w") as archive:
            for name, contents in files.items():
                archive.writestr(name, contents)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        url = f"https://github.com/lightzfpwings/OrcaView/releases/download/v{version}/{dest.name}"
        return UpdateAsset(dest.name, url, dest.stat().st_size, digest), dest

    def test_onefile_requires_exact_archive_and_matching_embedded_inventory(self):
        from orcaview.application.portable_replace import current_portable_installation
        for change in (lambda files: files.pop("LICENSE"),
                       lambda files: files.update({"Examples/../junk": b"junk"}),
                       lambda files: files.update({"other.txt": b"user"}),
                       lambda files: files.update({"OrcaView.exe": b"MZ unrelated application"}),
                       lambda files: files.update({"Examples/water.xyz": b"damaged"})):
            with self.subTest(change=change), self.assertRaises(UpdateDownloadError):
                install_portable(*self.flat_bundle("0.1.0a43", change), self.work)
        exe = install_portable(*self.flat_bundle("0.1.0a43"), self.work)
        self.assertEqual({p.name for p in exe.parent.iterdir()}, {"OrcaView.exe", "Examples", "LICENSE"})
        with patch("sys.platform", "win32"), patch.dict(os.environ, {"ORCAVIEW_PORTABLE_EXE": str(exe)}):
            self.assertEqual(current_portable_installation(), exe.parent)

    def test_onefile_upgrade_keeps_only_the_new_archive_across_updates(self):
        self.seed()
        (self.work / "private project.xyz").write_text("project")
        (self.target / "示例/water.xyz").write_text("edited")
        for version in ("0.1.0a43", "0.1.0a44", "0.1.0a45"):
            (self.target / "backup").mkdir()
            (self.target / "stale.txt").write_text("old")
            install_portable(*self.flat_bundle(version), self.target)
            self.assertEqual({p.name for p in self.target.iterdir()}, {"OrcaView.exe", "LICENSE", "Examples"})
            self.assertEqual((self.target / "Examples/imports/ethanol.mol").read_text(), version)
            self.assertEqual((self.target / "Examples/water.xyz").read_text(), version)
            self.assertEqual((self.work / "private project.xyz").read_text(), "project")
            self.assertFalse(self.backup.exists())
            self.assertFalse(tuple(self.work.glob(".orcaview-install-*")))
            self.assertFalse(tuple(self.work.glob("*.update-lock")))

    def seed(self, legacy=False):
        asset, path = self.bundle("0.1.0a40")
        (self.target).rmdir()
        install_portable(asset, path, self.work).parent.rename(self.target)
        if legacy:
            (self.target / "python/orcaview-files.json").unlink()
            (self.target / "ThirdParty").mkdir()
            (self.target / "ThirdParty/SOURCES.txt").write_text("legacy")
            (self.target / "OrcaView-cli.exe").write_text("legacy")
            (self.target / "LICENSE.txt").write_text("legacy")

    def frozen_backup(self):
        from orcaview.application import portable_replace as updater
        for root, version in ((self.backup, "0.1.0a90"), (self.target, "0.1.0a92")):
            with zipfile.ZipFile(self.flat_bundle(version)[1]) as bundle:
                bundle.extractall(root)
        (self.backup / updater._BACKUP_MARK).write_text(json.dumps(str(self.target)))
        (self.backup / updater._BACKUP_EXE_DIGEST).write_text(updater._digest(self.backup / "OrcaView.exe"))
        (self.backup / updater._MIGRATED_EXAMPLES).write_bytes(b"1")
        lock = self.target.with_name("." + self.target.name + ".update-lock")
        lock.write_bytes(b"0")
        return lock

    def first_windows_launch(self):
        from orcaview.application import portable_replace as updater
        with patch("sys.platform", "win32"), patch.dict(os.environ, {"ORCAVIEW_PORTABLE_EXE": str(self.target / "OrcaView.exe")}):
            updater.finish_portable_update_on_launch()

    def test_frozen_windows_backup_retires_on_first_launch_and_recovers_only_personal_files(self):
        lock = self.frozen_backup()
        for root in (self.target, self.backup):
            (root / "Examples/water.xyz").write_text("edited sample")
        (self.backup / "Examples/custom.inp").write_text("personal calculation")
        (self.target / "LICENSE").unlink()
        (self.target / "backup").mkdir()
        neighbor = self.work / "outside.xyz"
        neighbor.write_text("neighbor")
        self.first_windows_launch()
        self.first_windows_launch()
        self.assertFalse(lock.exists())
        self.assertFalse(self.backup.exists())
        self.assertEqual({p.name for p in self.target.iterdir()}, {"Examples", "LICENSE", "OrcaView.exe"})
        self.assertEqual((self.target / "LICENSE").read_text(), "license")
        self.assertEqual((self.target / "Examples/water.xyz").read_text(), "0.1.0a92")
        recovered, = self.work.glob("*.recovered-files-*")
        self.assertEqual({p.read_text() for p in recovered.rglob("*") if p.is_file()}, {"edited sample", "personal calculation"})
        self.assertEqual(len([p for p in recovered.rglob("*") if p.is_file()]), 2)
        self.assertEqual(neighbor.read_text(), "neighbor")
        self.assertFalse(list(self.work.glob(".orcaview-install-*")))

    def test_offline_install_retires_stock_legacy_backup_without_creating_recovery_folder(self):
        lock = self.frozen_backup()
        install_portable(*self.flat_bundle("0.1.0a93"), self.target)
        self.assertFalse(self.backup.exists())
        self.assertFalse(lock.exists())
        self.assertFalse(list(self.work.glob("*.recovered-files-*")))

    def test_legacy_windows_cleanup_preserves_links_without_changing_external_files(self):
        self.frozen_backup()
        outside = self.work / "user-projects"
        outside.mkdir()
        sentinel = outside / "water.xyz"
        sentinel.write_text("external calculation")
        shutil.rmtree(self.target / "Examples")
        try:
            (self.target / "Examples").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable")
        self.first_windows_launch()
        self.assertFalse(self.backup.exists())
        self.assertFalse((self.target / "Examples").is_symlink())
        self.assertEqual((self.target / "Examples/water.xyz").read_text(), "0.1.0a92")
        self.assertEqual(sentinel.read_text(), "external calculation")
        recovered, = self.work.glob("*.recovered-files-*")
        self.assertTrue((recovered / "installed/Examples").is_symlink())

    def test_first_launch_leaves_foreign_markers_and_modified_backup_launchers_untouched(self):
        from orcaview.application import portable_replace as updater
        lock = self.frozen_backup()
        sentinel = self.target / "personal.xyz"
        sentinel.write_text("keep")
        mark = self.backup / updater._BACKUP_MARK
        for owner in (str(self.work / "other"), str(self.target)):
            mark.write_text(json.dumps(owner))
            if owner == str(self.target):
                (self.backup / updater._BACKUP_EXE_DIGEST).write_text("0" * 64)
            self.first_windows_launch()
            self.assertTrue((self.backup / "OrcaView.exe").exists())
            self.assertTrue(lock.exists())
            self.assertTrue(sentinel.exists())

    def test_first_launch_resumes_only_committed_windows_cleanup(self):
        from orcaview.application import portable_replace as updater
        from orcaview.application.update_download import prepare_portable_update
        self.seed()
        pending = prepare_portable_update(*self.flat_bundle("0.1.0a92"), self.target)
        work = pending.staged.parent
        with patch.object(updater, "_remove_update_workspace", side_effect=PermissionError("locked DLL")), \
                self.assertRaisesRegex(OSError, "new version is installed"):
            updater.activate(pending.staged, self.target, True, pending.expected)
        rollback = self.work / ".orcaview-install-rollback"
        shutil.copytree(work / "previous", rollback / "previous")
        self.first_windows_launch()
        self.assertFalse(work.exists())
        self.assertTrue((rollback / "previous/OrcaView.exe").is_file())

    def test_first_launch_recognizes_a91_post_commit_error_but_preserves_failed_rollback(self):
        from orcaview.application import portable_replace as updater
        self.frozen_backup()
        work = self.work / ".orcaview-install-a91"
        shutil.copytree(self.backup, work / "previous")
        plan = {"target": str(self.target), "windows": True, "package": "OrcaView-0.1.0a92-Windows-x64-portable",
                "helper_token": "a" * 32, "expected": updater.fingerprint(work / "previous", True)}
        (work / "update.json").write_text(json.dumps(plan))
        (work / "ready").touch()
        error = work / "update-error.txt"
        error.write_text("Could not restore the installation.")
        self.first_windows_launch()
        self.assertTrue((work / "previous/OrcaView.exe").exists())
        (work / "previous/OrcaView.exe").unlink()  # a91 deleted the EXE before encountering a locked file.
        error.write_text(f"OrcaView update needs attention.\nThe new version is installed, but its temporary files "
                         f"could not be removed: {work}\nInstallation: {self.target}\nUpdate log: {work}", encoding="utf-8")
        self.first_windows_launch()
        self.assertFalse(work.exists())

    def test_parent_selection_updates_one_windows_install_and_preserves_ambiguous_siblings(self):
        parent = self.work / "installations"
        old = install_portable(*self.flat_bundle("0.1.0a90"), parent)
        self.assertEqual(install_portable(*self.flat_bundle("0.1.0a91"), parent), old)
        self.assertEqual(list(parent.iterdir()), [old.parent])
        second = parent / "OrcaView-0.1.0a91-Windows-x64-portable"
        shutil.copytree(old.parent, second)
        with self.assertRaisesRegex(UpdateDownloadError, "Multiple OrcaView installations"):
            install_portable(*self.flat_bundle("0.1.0a92"), parent)
        self.assertEqual(set(parent.iterdir()), {old.parent, second})

    def test_legacy_upgrade_reuses_named_directory_and_removes_retired_components(self):
        self.seed(legacy=True)
        (self.target / "retired.txt").write_text("data")
        (self.target / "示例/water.xyz").write_text("user-edited example")
        asset, path = self.bundle("0.1.0a42")
        self.assertEqual(install_portable(asset, path, self.target), self.target / "OrcaView.exe")
        self.assertEqual((self.target / self.init).read_text(), "0.1.0a42")
        self.assertEqual({p.name for p in self.target.iterdir()}, {"OrcaView.exe", "python", "示例"})
        self.assertEqual((self.target / "示例/water.xyz").read_text(), "0.1.0a42")
        self.assertFalse(self.backup.exists())

    def test_nested_unmanaged_files_are_removed_instead_of_merged(self):
        self.seed()
        (self.target / "示例/water.xyz").write_text("custom")
        (self.target / "示例/my input.inp").write_text("input")
        (self.target / "python/extra-data").write_text("user addition")
        install_portable(*self.bundle("0.1.0a42"), self.target)
        self.assertEqual((self.target / "示例/water.xyz").read_text(), "0.1.0a42")
        self.assertFalse((self.target / "python/extra-data").exists())
        self.assertFalse((self.target / "示例/my input.inp").exists())

    def test_relaunch_failure_rolls_back_and_pending_cancellation_leaves_installation_untouched(self):
        from orcaview.application import portable_replace
        from orcaview.application.update_download import prepare_portable_update
        self.seed()
        (self.target / "recover-me.txt").write_text("old")
        asset, path = self.bundle("0.1.0a42")
        pending = prepare_portable_update(asset, path, self.target)
        pending.discard()
        self.assertFalse(pending.staged.parent.exists())
        self.assertFalse(self.backup.exists())
        pending = prepare_portable_update(asset, path, self.target)
        with patch.object(portable_replace.subprocess, "Popen", side_effect=OSError("nt loader")):
            with self.assertRaisesRegex(OSError, "nt loader"):
                portable_replace.activate(pending.staged, self.target, True, pending.expected, relaunch=True)
        self.assertEqual((self.target / self.init).read_text(), "0.1.0a40")
        self.assertEqual((self.target / "recover-me.txt").read_text(), "old")
        self.assertFalse(self.backup.exists())
        pending.discard()
        self.assertFalse(pending.staged.parent.exists())

    def test_failed_publish_and_rollback_keeps_the_original_tree_for_recovery(self):
        from orcaview.application import portable_replace
        from orcaview.application.update_download import prepare_portable_update

        self.seed()
        pending = prepare_portable_update(*self.flat_bundle("0.1.0a43"), self.target)
        previous = pending.staged.parent / "previous"
        move = portable_replace._move

        def denied_after_retiring_original(source, destination):
            if destination == self.target:
                raise PermissionError("installation no longer writable")
            move(source, destination)

        with patch.object(portable_replace, "_move", side_effect=denied_after_retiring_original), \
                self.assertRaisesRegex(OSError, "previous version is at"):
            portable_replace.activate(pending.staged, self.target, True, pending.expected)
        pending.discard()
        self.assertEqual((previous / self.init).read_text(), "0.1.0a40")
        self.assertTrue((pending.staged / "OrcaView.exe").is_file())
        self.assertFalse(self.backup.exists())

    def test_stale_preparations_and_unrelated_backups_are_left_alone(self):
        from orcaview.application import portable_replace
        from orcaview.application.update_download import prepare_portable_update
        self.seed()
        asset, path = self.bundle("0.1.0a42")
        pending = prepare_portable_update(asset, path, self.target)
        self.backup.mkdir()
        (self.backup / "unrelated.txt").write_text("unrelated")
        install_portable(asset, path, self.target)
        with self.assertRaisesRegex(ValueError, "installation has changed"):
            portable_replace.activate(pending.staged, self.target, True, pending.expected)
        pending.discard()
        self.assertEqual((self.backup / "unrelated.txt").read_text(), "unrelated")
        self.assertEqual((self.target / self.init).read_text(), "0.1.0a42")

    def test_clean_replacement_unlinks_old_symlinks_without_removing_their_targets(self):
        self.seed()
        external = self.work / "external"
        external.mkdir()
        marker = external / "keep.txt"
        marker.write_text("{}")
        try:
            (self.target / "external-link").symlink_to(external, target_is_directory=True)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows did not grant symbolic-link creation")
            raise
        install_portable(*self.flat_bundle("0.1.0a43"), self.target)
        self.assertTrue(marker.is_file())
        self.assertFalse((self.target / "external-link").is_symlink())

    def test_shared_folder_with_a_launcher_is_not_an_installation_replacement_target(self):
        self.seed()
        with patch.object(Path, "home", return_value=self.target):
            with self.assertRaisesRegex(UpdateDownloadError, "dedicated OrcaView installation folder"):
                install_portable(*self.flat_bundle("0.1.0a43"), self.target)
        self.assertEqual((self.target / self.init).read_text(), "0.1.0a40")
