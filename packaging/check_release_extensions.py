"""Check extension assets with the packaged app on its native operating system."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from orcaview.application.updates import _version_key


def check_windows_icon(binary):
    """Compare the shell's executable icon with the independent multi-size artwork."""
    import ctypes
    from ctypes import wintypes

    class IconInfo(ctypes.Structure):
        _fields_ = [("icon", wintypes.BOOL), ("hot_x", wintypes.DWORD), ("hot_y", wintypes.DWORD),
                    ("mask", wintypes.HBITMAP), ("color", wintypes.HBITMAP)]

    shell, user, gdi = ctypes.windll.shell32, ctypes.windll.user32, ctypes.windll.gdi32
    user.GetDC.restype = wintypes.HDC
    dc = wintypes.HDC(user.GetDC(None))

    def pixels(path, size):
        icon = wintypes.HICON()
        info = IconInfo()
        try:
            result = shell.SHDefExtractIconW(str(path), 0, 0, ctypes.byref(icon), None, size)
            assert result == 0 and icon.value, f"No {size}px application icon in {path}"
            assert user.GetIconInfo(icon, ctypes.byref(info)) and info.color, path
            header = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, size, -size, 1, 32,
                                                              0, 0, 0, 0, 0, 0))
            data = ctypes.create_string_buffer(size * size * 4)
            rows = gdi.GetDIBits(dc, wintypes.HBITMAP(info.color), 0, size, data, header, 0)
            assert rows == size, f"Could not read {size}px application icon in {path}"
            return data.raw
        finally:
            if info.color:
                gdi.DeleteObject(wintypes.HBITMAP(info.color))
            if info.mask:
                gdi.DeleteObject(wintypes.HBITMAP(info.mask))
            if icon.value:
                user.DestroyIcon(icon)

    try:
        artwork = Path(__file__).resolve().parent / "desktop" / "OrcaView.ico"
        for size in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256):
            assert pixels(binary, size) == pixels(artwork, size), f"Application icon mismatch at {size}px"
        label = ctypes.create_unicode_buffer(128)
        result = ctypes.windll.shlwapi.SHLoadIndirectString(f"@{binary},-1", label, len(label), None)
        assert result == 0 and label.value == "OrcaView", "Missing taskbar relaunch name"
    finally:
        user.ReleaseDC(None, dc)


@contextmanager
def open_package(assets, prefix, work):
    if sys.platform == "darwin":
        mount = work / "disk"
        mount.mkdir()
        dmg, = (path for path in assets.glob(prefix + "?macOS-arm64.dmg") if path.is_file())
        subprocess.run(["hdiutil", "attach", "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", mount, dmg],
                       check=True)
        try:
            app = mount / "OrcaView.app"
            subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
            yield app / "Contents/MacOS/OrcaView", mount / "Examples"
        finally:
            subprocess.run(["hdiutil", "detach", mount], check=True)
    elif sys.platform == "win32":
        with ZipFile(assets / (prefix + "-Windows-x64-portable.zip")) as archive:
            assert {path.split("/")[0] for path in archive.namelist()} == {"OrcaView.exe", "LICENSE", "Examples"}
            archive.extractall(work)
        check_windows_icon(work / "OrcaView.exe")
        yield work / "OrcaView.exe", work / "Examples"
    elif sys.platform.startswith("linux"):
        name = prefix + "-Linux-x86_64"
        with tarfile.open(assets / (name + ".tar.gz")) as archive:
            archive.extractall(work, filter="data")
        yield work / name / "OrcaView", work / name / "Examples"
    else:
        raise ValueError(f"Unknown release platform: {sys.platform}")


def check_vibration_export(run, binary, examples, work, env, version):
    """Run the public launcher without a host encoder, then decode both movies."""
    command_dir = work / "commands"
    command_dir.mkdir()
    movie_env = dict(env, PATH=str(command_dir))
    movie_env.pop("IMAGEIO_FFMPEG_EXE", None)
    if sys.platform == "win32":
        # Each launcher invocation removes its private runtime after it exits.
        with ZipFile(binary) as payload:
            member, = (name for name in payload.namelist()
                       if name.startswith("python/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-")
                       and name.endswith(".exe"))
            encoder = Path(payload.extract(member, work))
    elif sys.platform == "darwin":
        encoder, = (binary.parents[1] / "Frameworks/imageio_ffmpeg/binaries").glob("ffmpeg-*")
    else:
        # The Linux shell launcher uses dirname to locate its private Python.
        (command_dir / "dirname").symlink_to(shutil.which("dirname"))
        encoder, = binary.parent.glob("python/lib/python*/site-packages/imageio_ffmpeg/binaries/ffmpeg-*")

    water = examples / "water-opt-freq.out"
    run("project", water, "-o", "water.oview.json")
    if _version_key(version) >= _version_key("0.1.0a91"):
        saved = json.loads((work / "water.oview.json").read_text(encoding="utf-8"))
        echoed, = saved["log_report"]["input_settings"]
        spec = saved["calculation"]
        assert echoed["calculation"] == spec and spec["job_type"] == "OPT_FREQ"
        assert (spec["method"], spec["basis"], spec["cores"], spec["maxcore_mb"]) == ("B3LYP", "def2-SVP", 1, 500)
        if _version_key(version) >= _version_key("0.1.0b4"):
            criteria = saved["log_report"]["optimization_criteria"]
            assert len(criteria) == 16 and len({row["energy_line"] for row in criteria}) == 4
            assert (criteria[0]["name"], criteria[0]["value"], criteria[0]["threshold"],
                    criteria[0]["converged"], criteria[0]["line"]) == ("RMS gradient", .0062620766, .0001, False, 963)
            assert all(row["converged"] for row in criteria[-4:])
        deck = run("preview", "water.oview.json", "--job", "OPT_TS_FREQ", "--set", "geom.Calc_Hess=true")
        assert " OptTS Freq\n" in deck and "  Calc_Hess true\n" in deck
    points = json.loads(run("results", "water.oview.json", "--optimization"))["runs"][0]["points"]
    assert [p["step"] for p in points] == [1, 2, 3, 4, None] and points[3]["energy"] > points[2]["energy"]
    modes = json.loads(run("results", "water.oview.json", "--normal-modes"))["groups"][0]["modes"]
    assert [(m["index"], m["frequency"]) for m in modes] == [(6, 1637.65), (7, 3787.02), (8, 3882.)]
    for extension, frame_count in (("gif", 25), ("mp4", 75)):
        target = work / f"water bend.{extension}"
        run("vibration", "water.oview.json", target, "--mode", "6", "--rotate", "x:90", child_env=movie_env)
        data = target.read_bytes()
        if extension == "gif":
            assert data[:6] == b"GIF89a" and b"NETSCAPE2.0" in data
        else:
            assert data[4:8] == b"ftyp" and b"avc1" in data
        decoded = subprocess.run([encoder, "-v", "error", "-i", target, "-vf", "scale=32:24", "-pix_fmt", "rgb24",
                                  "-f", "rawvideo", "pipe:1"], capture_output=True, check=True, timeout=90)
        size = 32 * 24 * 3
        frames = [decoded.stdout[i:i + size] for i in range(0, len(decoded.stdout), size)]
        assert len(decoded.stdout) == frame_count * size and len(set(frames)) > 8, target
    print("Water optimization: four steps and one final energy. Mode 6: 25 GIF frames and 75 H.264 frames.")


def check_wavefunction_exports(run, examples, work):
    sample = examples / "Orbitals/formaldehyde.molden.input"
    surface = work / "formaldehyde.ply"
    run("wavefunction", "surface-esp", sample, "-o", surface)
    with surface.open(encoding="ascii") as mesh:
        header = []
        for line in mesh:
            if line.strip() == "end_header":
                break
            header.append(line.strip())
        assert "property double esp_Eh_per_e" in header and "element vertex 24054" in header
        vertices = [next(mesh).split() for _ in range(24054)]
    low = min(vertices, key=lambda row: float(row[3]))
    high = max(vertices, key=lambda row: float(row[3]))
    assert abs(float(low[3]) + .05970727) < 1e-6 and int(low[4]) > int(low[6])
    assert abs(float(high[3]) - .04571680) < 1e-6 and int(high[6]) > int(high[4])

    cube = work / "electronic-charge.cube"
    run("wavefunction", "field", "charge-density", sample, "-o", cube)
    lines = cube.read_text(encoding="ascii").splitlines()
    assert lines[:2] == ["OrcaView charge-density", "e/bohr^3"]
    atom_count = int(lines[2].split()[0])
    density = [float(value) for line in lines[6 + atom_count:] for value in line.split()]
    assert min(density) < -1 and max(density) <= 0
    nbo = json.loads(run("wavefunction", "nbo", sample))
    assert abs(nbo["lewis_electrons"] - 15.89671) < 2e-5
    print("Verified packaged formaldehyde surface ESP, electronic charge density and natural bond orbitals.")


def check_path_formats(run, work):
    iteration_log = work / "reaction.NEB.log"
    iteration_log.write_text("NEB log file generated by ORCA\niteration : 0\nnim : 2\n"
                             "energy : -1.1 -1.0\n>\n", encoding="ascii")
    trajectory = work / "reaction_MEP.allxyz"
    trajectory.write_text("2\nCoordinates from ORCA-job reaction_MEP NEB Path Image 1 E -1.100000000000\n"
                          "H 0 0 0\nH 0 0 0.7\n>\n"
                          "2\nCoordinates from ORCA-job reaction_MEP NEB Path Image 2 E -1.000000000000\n"
                          "H 0 0 0\nH 0 0 0.9\n>\n", encoding="ascii")
    project = work / "reaction.oview.json"
    run("project", iteration_log, "-o", project)
    saved = json.loads(project.read_text(encoding="utf-8"))
    path, = saved["log_report"]["neb_paths"]
    assert path["iteration"] == 0
    assert [(p["image"], p["trajectory_frame"], p["atoms"][1]["z"]) for p in path["points"]] == [
        (0, 1, .7), (1, 2, .9)]
    image = work / "neb-trajectory.png"
    run("gui", trajectory, "--window-size", "800", "560", "--screenshot", image)
    data = image.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == (800, 560)
    print("Opened an ORCA .NEB.log with matching frames and rendered .allxyz in the packaged app.")


def check(assets, version):
    prefix = "OrcaView-" + version
    manifest = "SHA256UMS.txt"
    checksums = {name: digest for digest, name in
                 (line.split("  ", 1) for line in (assets / manifest).read_text().splitlines())}
    for path in assets.iterdir():
        if path.is_file() and path.name != manifest:
            with path.open("rb") as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == checksums[path.name], path.name
    with TemporaryDirectory(prefix="orcaview-release-") as temporary:
        work = Path(temporary)
        for title in ("01-Language", "02-Color"):
            dest = work / title
            with ZipFile(assets / f"OrcaView-Extensions-{title}-{version}.zip") as bundle:
                assert bundle.testzip() is None and b"orcaview settings" in bundle.read("INSTALL.md")
                bundle.extractall(dest)
        languages = work / "01-Language/languages"
        qt_locales = ("zh_CN", "zh_TW", "de", "ja")
        assert {p.name for p in languages.glob("*.qm")} == {f"qtbase_{loc}.qm" for loc in qt_locales}
        colors = work / "02-Color/colors"
        assert {p.stem for p in colors.glob("*.json")} == {"contrast", "pastel", "grayscale"}
        env = dict(os.environ, ORCAVIEW_CONFIG_DIR=str(work / "preferences"), ORCAVIEW_HEADLESS="1")
        with open_package(assets, prefix, work) as (binary, examples):
            def run(*args, child_env=env):
                result = subprocess.run([binary, *args], cwd=work, env=child_env, capture_output=True,
                                        encoding="utf-8", errors="replace", timeout=180)
                if result.returncode:
                    raise RuntimeError(f"{args}: {result.returncode}\n{result.stdout}\n{result.stderr}")
                return result.stdout

            assert run("--version").strip() == version
            if sys.platform == "win32" and _version_key(version) >= _version_key("0.1.0b4"):
                methane = work / "methane.inchi"
                methane.write_text("InChI=1S/CH4/h1H4\n", encoding="ascii")
                preview = run("preview", methane)
                assert len([row for row in preview.splitlines() if row.lstrip().startswith("H ")]) == 4
            if _version_key(version) >= _version_key("0.1.0a90"):
                check_path_formats(run, work)
            if _version_key(version) >= _version_key("0.1.0a89"):
                name = "arbitrary.log" if _version_key(version) >= _version_key("0.1.0a91") else "two-frames_trj.xyz"
                trajectory = work / name
                trajectory.write_text("2\nFirst frame\nH 0 0 0\nH 0 0 0.7\n"
                                      "2\nSecond frame\nH 0 0 0\nH 0 0 0.9\n", encoding="ascii")
                image = work / "trajectory.png"
                run("gui", trajectory, "--window-size", "800", "560", "--screenshot", image)
                data = image.read_bytes()
                assert data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == (800, 560)
                print("Opened and rendered a two-frame XYZ trajectory in the packaged app.")
            if _version_key(version) >= _version_key("0.1.0a85"):
                check_wavefunction_exports(run, examples, work)
            if _version_key(version) >= _version_key("0.1.0a73"):
                orbitals = ["OH.molden.input", "water-homo.cube"]
                if _version_key(version) >= _version_key("0.1.0a76"):
                    orbitals.extend(("OH.uno.molden.input", "OH.unso.molden.input"))
                for name in orbitals:
                    image = work / (name + ".png")
                    run("gui", examples / "Orbitals" / name, "--workspace", "orbitals",
                        "--window-size", "1120", "780", "--screenshot", image)
                    data = image.read_bytes()
                    assert data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == (1120, 780), name
                print("Rendered in the packaged Orbitals workspace:", ", ".join(orbitals))
            if _version_key(version) >= _version_key("0.1.0a70"):
                # Exercise the bundled native PDB reader and the two packaged renderers offline.
                pdb = work / "glycine.pdb"
                pdb.write_text(
                    "ATOM      1  N   GLY A   1       0.000   0.000   0.000  1.00 20.00           N\n"
                    "ATOM      2  CA  GLY A   1       1.460   0.000   0.000  1.00 20.00           C\n"
                    "ATOM      3  C   GLY A   1       2.000   1.400   0.100  1.00 20.00           C\n"
                    "ATOM      4  O   GLY A   1       1.320   2.420   0.100  1.00 20.00           O\nEND\n",
                    encoding="ascii")
                for view in ("2d", "3d"):
                    run("render", pdb, f"glycine-{view}.png", "--view", view)
                two, three = ((work / f"glycine-{view}.png").read_bytes() for view in ("2d", "3d"))
                assert two.startswith(b"\x89PNG") and three.startswith(b"\x89PNG") and two != three
            if _version_key(version) >= _version_key("0.1.0a65"):
                check_vibration_export(run, binary, examples, work, env, version)
            if _version_key(version) >= _version_key("0.1.0a63"):
                dimer = work / "water-dimer.xyz"
                dimer.write_text("6\nWater dimer\nO 0 0 0\nH .96 0 0\nH -.25 .92 0\n"
                                 "O 4 .7 0\nH 4.65 1.4 0\nH 4.50 -.12 0\n", encoding="utf-8")
                steps = [
                    {"op": "set-bond", "atom_a": 2, "atom_b": 4, "order": 1, "style": "hydrogen_bond"},
                    {"op": "optimize-hbonds", "distance": 1.90, "angle": 170},
                    {"op": "measure", "atom_ids": [2, 4]},
                ]
                recipe = work / "hydrogen-bond.json"
                recipe.write_text(json.dumps(steps), encoding="utf-8")
                operations = json.loads(run("design", dimer, "--script", recipe))["operations"]
                assert operations[1]["force_field"] in ("MMFF94", "UFF"), operations
                assert abs(operations[2]["value"] - 1.90) < .05, operations
                print(f"Water dimer H···O distance: {operations[2]['value']:.3f} angstrom.")
            spectrum = ("spectrum", examples / "water-raman.out", "--table", "ir", "--format", "png")
            run(*spectrum, "-o", "ir-grid.png")
            run(*spectrum, "--no-grid", "-o", "ir-no-grid.png")
            with_grid, without_grid = ((work / name).read_bytes() for name in ("ir-grid.png", "ir-no-grid.png"))
            for image in (with_grid, without_grid):
                assert image[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", image[16:24]) == (1800, 1100)
            assert with_grid != without_grid
            hydroxyl = examples / "hydroxyl-populations.out"
            spins = run("results", hydroxyl, "--dataset", "mulliken-spin", "--format", "csv")
            assert ",1.024339,available" in spins and ",-0.024339,available" in spins
            run("render", hydroxyl, "spin.png", "--population", "mulliken-spin",
                "--population-scale", "bwr", "--population-symmetric")
            for table in ("1", "2"):
                run("spectrum", examples / "water-nmr.out", "--table", table, "--format", "png",
                    "-o", f"nmr-{table}.png")
            for name in ("spin.png", "nmr-1.png", "nmr-2.png"):
                assert (work / name).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", name
            water = examples / "water.xyz"
            assert "* xyz -1 2" in run("preview", water, "--charge", "-1", "--multiplicity", "2").splitlines()
            edited = work / "edited.inp"
            edited.write_text("! pbe0 def2-svp sp pal8\n%maxcore=2048\n* XYZ 0 1\nO 0 0 0\nH 0 1 0\nH 1 0 0\n*\n")
            normalized = run("preview", water, "--edit-input", edited)
            run("project", water, "--edit-input", edited, "-o", "edited.oview.json")
            assert "PBE0" in normalized and "nprocs 8" in normalized and "%maxcore 2048" in normalized
            assert run("preview", "edited.oview.json") == normalized
            run("gui", water, "--screenshot", "english.png")
            for locale in ("de", "ja", "zh-Hant", "zh-Hans"):
                selected = json.loads(run("settings", "language", "--directory", languages, "--locale", locale))
                assert set(selected["available"]) == {"en", "zh-Hans", "zh-Hant", "de", "ja"}
                assert selected["locale"] == locale and not selected["invalid_files"]
                assert json.loads(run("settings", "language")) == selected
            run("gui", water, "--screenshot", "chinese.png")
            english, chinese = ((work / name).read_bytes() for name in ("english.png", "chinese.png"))
            assert english[:8] == chinese[:8] == b"\x89PNG\r\n\x1a\n" and english != chinese
            render = ("--model", "space-filling", "--width", "240", "--height", "180", "--scale", "1")
            run("render", water, "default.bmp", *render)
            original = (work / "default.bmp").read_bytes()
            for palette in sorted(colors.glob("*.json")):
                installed = json.loads(run("settings", "appearance", "--import-palette", palette))
                assert installed["settings"]["palette_id"] == palette.stem
                assert installed["overrides"] == json.loads(palette.read_bytes())["colors"]
                run("render", water, "installed.bmp", *render)
                run("settings", "appearance", "--palette", "default")
                run("render", water, "one-off.bmp", *render, "--color-pack", palette)
                recolored, once = ((work / name).read_bytes() for name in ("installed.bmp", "one-off.bmp"))
                assert original[:2] == recolored[:2] == once[:2] == b"BM" and original != recolored == once
    print(f"Verified OrcaView {version} on {sys.platform}: spectrum PNGs, editable input, four locales and three color palettes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    check(args.assets.resolve(), args.version.removeprefix("v"))
