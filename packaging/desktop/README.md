# Linux and Windows portable builds

Run this from the repository root with CPython 3.13. Windows builds require Go 1.23 or later on PATH. The launcher uses only the Go standard library and is cross-compiled for Windows x64. The build verifies the checksums of the target-native Python, Qt, Shiboken, Open Babel, imageio-ffmpeg, NumPy and WebGPU distributions before assembly.

```shell
python3.13 packaging/desktop/build.py both
```

Use `linux` or `windows` for a single target. Pass `--cache <directory>` to reuse verified downloads. Finished packages are in `dist/<platform>/<version>/`. Each package includes an English interface and examples in `Examples/`. Open the OH UNO or UNSO wavefunction in `Examples/Orbitals/` to view natural occupations and use **Orbital decomposition**. The water HOMO Cube in the same directory supports Becke and Hirshfeld atomic shares when selected as an orbital amplitude. [Orbital guide](../../docs/ORBITALS.md) The bundled FFmpeg executable exports vibrational modes from `water-opt-freq.out` as animated GIF or H.264 MP4.

The Go launcher links the checked-in `resources_windows_amd64.syso`. It contains the application's icon group and display name for Windows Explorer and the taskbar. When changing `src/orcaview/gui/assets/orcaview.png`, regenerate both `OrcaView.ico` and the resource object with Pillow 13.0.0 and `go-winres` v0.3.3. Add the directory containing the installed `go-winres` executable to PATH before running the generator.

```shell
go install github.com/tc-hib/go-winres@v0.3.3
python packaging/desktop/generate_windows_icon.py
```

Build both optional extensions with `python packaging/build_extension_kit.py` from an environment with Qt 6.8.3. Run `python packaging/build_encoder_sources.py` to assemble the FFmpeg source materials in `dist/sources/<version>/`. Once all three platform builds, the extensions and the source archive are present, run `python packaging/stage_release.py` to collect the downloads and their SHA-256 manifest.

- **Windows x64**. Extract the ZIP into a dedicated folder. Its contents are `OrcaView.exe`, `LICENSE` and `Examples`. Double-click the EXE or run `.\OrcaView.exe --version`. Each launch expands the embedded runtime into a private temporary directory and removes it on normal exit.
- **Linux x86-64**. Extract the tarball and launch `./OrcaView` on a graphical desktop. Qt requires glibc 2.28 or newer and desktop libraries including `libxcb-cursor0` and `libxkbcommon-x11-0` on Debian/Ubuntu. Run `./OrcaView --version` to check the launcher. The runtime contains the required third-party notices.

The runtime includes licenses and source references for the bundled dependencies. Both platform launchers run the same CLI and can launch a separately installed ORCA. The runner can cancel a process group on Linux or terminate a Windows Job Object containing the job's subprocesses. [Command-line guide](../../docs/CLI.md) · [Third-party notices and sources](../../THIRD_PARTY_NOTICES.md)
