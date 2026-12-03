"""Exercise the release launcher and headless CLI on its native platform."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from check_release_extensions import open_package


_ENGINE_SOURCE = '''package main

import (
    "fmt"
    "os"
    "strings"
)

func main() {
    if len(os.Args) == 2 && os.Args[1] == "--version" {
        fmt.Println("Program Version 6.1.1")
        return
    }
    if len(os.Args) != 2 {
        os.Exit(3)
    }
    input, err := os.ReadFile(os.Args[1])
    if err != nil || !strings.Contains(string(input), "* xyz 0 1") {
        os.Exit(4)
    }
    if err := os.WriteFile("fixture.gbw", []byte("test artifact"), 0600); err != nil {
        os.Exit(5)
    }
    fmt.Println("FINAL SINGLE POINT ENERGY     -75.0")
    fmt.Println("ORCA TERMINATED NORMALLY")
}
'''


def _engine(work):
    source = work / "fixture.go"
    source.write_text(_ENGINE_SOURCE, encoding="ascii")
    executable = work / ("fixture.exe" if os.name == "nt" else "fixture-engine")
    subprocess.run(["go", "build", "-trimpath", "-o", executable, source], check=True, timeout=240)
    return executable


def _verify_digest(assets, version):
    suffixes = {"darwin": ".macOS-arm64.dmg", "win32": "-Windows-x64-portable.zip", "linux": "-Linux-x86_64.tar.gz"}
    name = "OrcaView-" + version + suffixes[sys.platform]
    checksums = (assets / "SHA256UMS.txt").read_text(encoding="ascii").splitlines()
    expected, = (row.split()[0] for row in checksums if row.endswith("  " + name))
    with (assets / name).open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == expected, name


def _checks(run, work, examples, version, engine):
    assert run("--version").decode().strip() == version
    help_text = run("--help").decode()
    assert all(command in help_text for command in ("project", "run", "results", "wavefunction", "render"))
    # Exercise real redirected stdin/stdout with both UTF-8 and Windows newlines.
    deck = "\ufeff# 三平台\r\n! B3LYP def2-SVP SP\r\n".encode()
    assert run("native-input", "-", input_bytes=deck) == deck

    water = examples / "water.xyz"
    log = examples / "water-opt-freq.out"
    timeline = work / "structure 轨迹.xyz"
    first = water.read_text(encoding="utf-8").splitlines()
    second = [*first[:2], "O 1.25 0 0", *first[3:]]
    timeline.write_text("\n".join(first + second) + "\n", encoding="utf-8")
    run("project", timeline, "--frame", "2", "-o", "selected.oview.json")
    assert "1.25000000" in run("preview", "selected.oview.json").decode()
    assert b"* xyz 0 1" in run("preview", log)
    assert "1.25000000" in run("results", timeline, "--frame", "2", "--format", "xyz").decode()

    attempt = json.loads(run("run", water, "--orca", engine, "--cores", "1", "--workdir", "attempts"))
    assert attempt["state"] == "succeeded" and attempt["exit_code"] == 0 and attempt["normal_termination"], attempt
    detail = json.loads(run("attempts", "attempts", "--id", attempt["attempt_id"], "--artifacts"))
    assert "fixture.gbw" in json.dumps(detail), detail
    native = work / "native.inp"
    literal = b"! HF STO-3G SP PrintBasis\r\n%maxcore 128\r\n* xyz 0 1\r\nH 0 0 0\r\nH .75 0 0\r\n*\r\n"
    native.write_bytes(literal)
    raw = json.loads(run("run", native, "--native", "--orca", engine, "--workdir", "native-attempts"))
    assert raw["state"] == "succeeded", raw
    assert (Path(raw["directory"]) / native.name).read_bytes() == literal

    run("spectrum", examples / "water-raman.out", "--table", "ir", "--format", "pdf", "-o", "ir.pdf")
    assert (work / "ir.pdf").read_bytes().startswith(b"%PDF-")
    run("curve", log, "optimization.pdf", "--kind", "optimization")
    assert (work / "optimization.pdf").read_bytes().startswith(b"%PDF-")
    wavefunction = examples / "Orbitals" / "OH.molden.input"
    composition = json.loads(run("wavefunction", "composition", wavefunction, "--method", "lowdin",
                                 "--orbital", "HOMO", "--spin", "beta"))
    assert len(composition["rows"]) == 2 and abs(composition["total_percent"] - 100) < .01, composition
    run("wavefunction", "render", wavefunction, "orbital.png", "--orbital", "HOMO", "--spin", "beta",
        "--width", "320", "--height", "240")
    assert (work / "orbital.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    for polymer, sequence in (("protein", "AGST"), ("dna", "ACGT")):
        project = polymer + ".oview.json"
        operation = {"op": "generate-biopolymer", "polymer": polymer, "value": sequence}
        run("design", "--script", "-", "-o", project, input_bytes=json.dumps([operation]).encode())
        images = []
        for style in ("ribbon", "cartoon"):
            path = f"{polymer}-{style}.png"
            run("render", project, path, "--view", style, "--view-along", "x", "--rotate", "y:23",
                "--width", "320", "--height", "240")
            images.append((work / path).read_bytes())
        assert all(data.startswith(b"\x89PNG\r\n\x1a\n") for data in images) and images[0] != images[1]
    print("Verified packaged CLI: UTF-8 streams, frames, ORCA launcher, spectra, orbitals and biomolecular views.",
          flush=True)


def _windows_runtime_checks(launcher, work, env):
    runtime = work / "runtime-tests"
    with ZipFile(launcher) as app:
        app.extractall(runtime)
    tests = Path(__file__).resolve().parents[1] / "tests"
    script = tests / "test_windows_execution.py"
    assert script.is_file(), script
    python = runtime / "python/python.exe"
    subprocess.run([python, "-I", "-B", "-m", "unittest", "discover", "-s", tests,
                    "-p", script.name, "-v"], check=True, cwd=runtime, env=env, timeout=240)


def check(assets, version):
    _verify_digest(assets, version)
    with TemporaryDirectory(prefix="orcaview-cli-") as folder:
        work = Path(folder).resolve()
        engine = _engine(work)
        with open_package(assets, "OrcaView-" + version, work) as (launcher, examples):
            env = dict(os.environ, ORCAVIEW_CONFIG_DIR=str(work / "preferences"), ORCAVIEW_HEADLESS="1",
                       QT_QPA_PLATFORM="offscreen")
            for name in ("PYTHONHOME", "PYTHONPATH"):
                env.pop(name, None)

            def run(*args, input_bytes=None):
                command = [str(launcher), *map(str, args)]
                result = subprocess.run(command, input=input_bytes, capture_output=True, cwd=work, env=env,
                                        timeout=180)
                if result.returncode:
                    raise RuntimeError(f"Command {command[1:]} returned {result.returncode}\n"
                                       + result.stdout.decode("utf-8", errors="replace")
                                       + result.stderr.decode("utf-8", errors="replace"))
                return result.stdout

            _checks(run, work, examples, version, engine)
            if sys.platform == "win32":
                _windows_runtime_checks(launcher, work, env)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("tag")
    cli = parser.parse_args()
    check(cli.assets.resolve(), cli.tag.removeprefix("v"))
