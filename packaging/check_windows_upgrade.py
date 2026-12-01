"""Upgrade published Windows packages and compare the installation to the release ZIP."""

import argparse
import hashlib
from importlib.machinery import SourcelessFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile


def archive_in(folder):
    archive, = folder.glob("*-Windows-x64-portable.zip")
    line, = (line for line in (folder / "SHA256UMS.txt").read_text().splitlines() if line.endswith("  " + archive.name))
    with archive.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == line.split()[0], archive
    return archive


def frozen_replace(target, package, work):
    # Intermediate releases are no longer offered by the live release channel.
    # Load the unmodified Python 3.13 helper shipped inside the old executable.
    with ZipFile(target / "OrcaView.exe") as exe:
        name = "python/Lib/site-packages/orcaview/application/portable_replace.pyc"
        program = work / "old_helper.pyc"
        program.write_bytes(exe.read(name))
    loader = SourcelessFileLoader("frozen_updater", str(program))
    helper = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(helper)
    program.unlink()
    with TemporaryDirectory(dir=target.parent, prefix=".orcaview-install-") as tmp:
        staged = Path(tmp) / package.stem
        with ZipFile(package) as archive:
            archive.extractall(staged)
        arguments = [staged, target]
        if hasattr(helper, "_retire_backup"):  # a90's activate() takes an explicit backup path.
            arguments.append(target.with_name(target.name + ".previous"))
        helper.activate(*arguments, True, helper.fingerprint(target, True))


def published_replace(target, package):
    command = [target / "OrcaView.exe", "update", "replace-current", "--archive", package]
    result = subprocess.run(command, cwd=target.parent, capture_output=True, text=True, timeout=180)
    assert result.returncode == 0, (result.stdout, result.stderr)
    report = json.loads(result.stdout)
    assert report["status"] == "scheduled" and Path(report["path"]) == target, report
    error = Path(report["error_file"])
    with ZipFile(package) as bundle:
        size = bundle.getinfo("OrcaView.exe").file_size
    deadline = time.monotonic() + 120
    while error.parent.exists() or not (target / "OrcaView.exe").is_file():
        if error.exists():
            raise AssertionError(error.read_text(encoding="utf-8"))
        if time.monotonic() > deadline:
            raise TimeoutError(f"Detached update did not finish in {target}")
        time.sleep(.2)
    assert (target / "OrcaView.exe").stat().st_size == size


def verify(oldest, previous, release, version, published):
    for direct in (True, False):
        with TemporaryDirectory(prefix="orcaview-upgrade-") as tmp:
            work = Path(tmp).resolve()
            target = work / "OrcaView Test"
            with ZipFile(oldest) as bundle:
                bundle.extractall(target)
            outside = work / "work.xyz"
            outside.write_bytes(b"outside")
            if direct:
                (target / "Examples/water.xyz").write_bytes(b"edited example")
                (target / "backup").mkdir()
            else:
                frozen_replace(target, previous, work)
                assert (work / "OrcaView Test.previous/OrcaView.exe").is_file()
            if published:
                published_replace(target, release)
            else:
                frozen_replace(target, release, work)
            command = [target / "OrcaView.exe", "--version"]
            result = subprocess.run(command, cwd=work, capture_output=True, text=True, check=True, timeout=120)
            assert result.stdout.strip() == version, (result.stdout, result.stderr)
            with ZipFile(release) as bundle:
                names = set(bundle.namelist())
                expected = set(names) | {p.as_posix() for key in names for p in Path(key).parents if p != Path(".")}
                assert {p.relative_to(target).as_posix() for p in target.rglob("*")} == expected
                for name in names:
                    with (target / name).open("rb") as actual, bundle.open(name) as stock:
                        assert hashlib.file_digest(actual, "sha256").digest() == hashlib.file_digest(stock, "sha256").digest(), name
            remaining = set(work.iterdir()) - {target, outside}
            if direct:
                recovered, = remaining
                assert recovered.name.startswith(target.name + ".recovered-files-")
                assert [p.read_bytes() for p in recovered.rglob("*") if p.is_file()] == [b"edited example"]
            else:
                assert not remaining, remaining
            assert outside.read_bytes() == b"outside"
            print(f"Verified {'a90' if direct else 'a90 -> a91'} -> {version}, all {len(names)} release files matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("tag")
    parser.add_argument("--published", action="store_true", help="Use the older packaged CLI and live GitHub channel")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Run on native Windows with Python 3.13.")
    assets = args.assets.resolve()
    verify(archive_in(assets / "a90"), archive_in(assets / "a91"), archive_in(assets),
           args.tag.removeprefix("v"), args.published)
