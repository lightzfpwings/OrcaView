"""Restore user examples after upgrades made by the a42/a43 portable updater."""

import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

from .portable_replace import _LEGACY_EXAMPLES, _digest, _linked, _move, _real_file


_EXAMPLE_CATEGORIES = (("crystal.cif", "Structure-import"), ("water-wb97m2.inp", "ORCA-inputs"))


def _copy_custom_examples(old, new, root, inventory):
    """Copy changes from the previous examples into a private staging directory."""
    if _linked(old):
        if not os.path.lexists(new):
            if getattr(os.path, "isjunction", lambda path: False)(old):
                raise OSError(f"Cannot copy directory junction: {old}")
            new.symlink_to(os.readlink(old), target_is_directory=old.is_dir())
    elif old.is_dir():
        if _linked(new) or (new.exists() and not new.is_dir()):
            return
        new.mkdir(exist_ok=True)
        for child in old.iterdir():
            _copy_custom_examples(child, new / child.name, root, inventory)
    elif old.is_file():
        expected = inventory.get(old.relative_to(root).as_posix())
        if expected and _digest(old) == expected:
            return
        if not os.path.lexists(new) or _real_file(new):
            shutil.copy2(old, new)


def _merge_examples(source, dest, relative, expected):
    """Move examples into position, leaving genuine conflicts at the source."""
    if not os.path.lexists(dest):
        _move(source, dest)
        return
    if _linked(source) or _linked(dest):
        return
    if source.is_dir() and dest.is_dir():
        for child in source.iterdir():
            _merge_examples(child, dest / child.name, relative / child.name, expected)
        if not any(source.iterdir()):
            source.rmdir()
    elif _real_file(source) and _real_file(dest):
        before, after = _digest(source), _digest(dest)
        stock = expected.get(relative.as_posix())
        if before == after or before == stock:
            source.unlink()
        elif after == stock:
            os.replace(source, dest)


def _recover_conflict(source, examples, name):
    if os.path.lexists(source):
        # A new, private directory cannot collide with a user's chosen name.
        recovered = Path(tempfile.mkdtemp(prefix="Recovered-", dir=examples))
        _move(source, recovered / name)


def restore_linux_examples(target, backup, inventory, current):
    dest = target / "Examples"
    old = backup / _LEGACY_EXAMPLES
    if not any(key.startswith(_LEGACY_EXAMPLES + "/") for key in inventory):
        return False
    seed = target / "python/orcaview-examples.zip"
    if not _real_file(seed) or _digest(seed) != current.get("python/" + seed.name):
        raise ValueError("The bundled examples could not be verified.")
    expected = {key.removeprefix("Examples/"): digest for key, digest in current.items() if key.startswith("Examples/")}
    if any(Path(name).is_absolute() or ".." in Path(name).parts for name in expected):
        raise ValueError("The bundled example path is invalid.")
    if expected and all((dest / name).resolve().is_relative_to(dest) and _real_file(dest / name)
                        and _digest(dest / name) == digest for name, digest in expected.items()):
        return False  # A complete stock Examples tree was already installed.
    with tempfile.TemporaryDirectory(prefix=".orcaview-examples-", dir=target) as tmp:
        staged = Path(tmp) / "Examples"
        with zipfile.ZipFile(seed) as archive:
            if not expected or set(archive.namelist()) != set(expected):
                raise ValueError("The bundled example inventory is incomplete.")
            for name, digest in expected.items():
                path = Path(name)
                data = archive.read(name)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError("The bundled example file could not be verified.")
                output = staged / path
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(data)
        if not _linked(old) and old.is_dir():
            custom = Path(tmp) / "previous-content"
            _copy_custom_examples(old, custom, backup, inventory)
            renamed = _renamed_categories(inventory, old.name, expected)
            for entry in custom.iterdir():
                category = renamed.get(entry.name, entry.name)
                _merge_examples(entry, staged / category, Path(category), expected)
                _recover_conflict(entry, staged, category)
        if not os.path.lexists(dest):
            _move(staged, dest)
        else:
            _merge_examples(staged, dest, Path(), expected)
            _recover_conflict(staged, dest, "Examples")
    return True


def _renamed_categories(old_inventory, old_root, expected):
    renamed = {}
    for sample, category in _EXAMPLE_CATEGORIES:
        if f"{category}/{sample}" not in expected:
            continue
        for key in old_inventory:
            parts = key.split("/")
            if (len(parts) == 3 and parts[0] == old_root and parts[2] == sample
                    and parts[1] != category and not parts[1].isascii() and Path(parts[1]).name == parts[1]):
                renamed[parts[1]] = category
    return renamed


def restore_windows_categories(dest, old_inventory, current):
    expected = {key.removeprefix("Examples/"): val for key, val in current.items() if key.startswith("Examples/")}
    renamed = _renamed_categories(old_inventory, "Examples", expected)
    for previous_name, category in renamed.items():
        source = dest / previous_name
        if not os.path.lexists(source):
            continue
        # The frozen a43 updater copied the custom files and old category
        # directories alongside the newly extracted English folders.
        _merge_examples(source, dest / category, Path(category), expected)
        _recover_conflict(source, dest, category)
    return bool(renamed)
