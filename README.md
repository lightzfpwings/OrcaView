<img align="right" src="images/orcaview.png" width="100" alt="OrcaView icon">

# OrcaView by lightzfpwings

**Desktop GUI and command-line tools for ORCA quantum chemistry**<br>
**ORCA 量子化学图形界面与命令行工具**

> **OrcaView 于 2026 年 11 月 20 日首次发布** · **First released on 20 November 2026**<br>
> [Alpha 24 · 首发记录](HISTORY.md#first-release) · [Alpha 89 · GH Archive 公开记录（2026-12-01，UTC+8）](HISTORY.md#gh-archive) · [原始归档 · Raw archive](https://data.gharchive.org/2026-11-30-16.json.gz)

Build a molecule, prepare an ORCA input file, and inspect the results in the same project. Select a point on the optimization curve to recover its geometry, energy and original log line. Explore molecular orbitals, electrostatic potential and spectra offline.

从分子建模、生成 ORCA 输入文件到分析计算结果，都可以在同一个项目中完成。点击优化曲线上的一个点，就能找回该步的结构、能量和原始输出行。已有结果可在本地离线查看。

[**Download Beta 11 · 下载**](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) · [**36 Alpha releases · 全部 Alpha**](HISTORY.md#alpha) · [All releases · 所有版本](https://github.com/lightzfpwings/OrcaView/releases) · [Cite OrcaView · 引用](CITATION.cff) · [MIT License](LICENSE)

This is the download and update repository for **[lightzfpwings/OrcaView](https://github.com/lightzfpwings/OrcaView)**. Other projects with the same name are maintained separately.<br>
本项目由 **lightzfpwings** 维护，与其他账户下的同名项目相互独立。反馈问题或引用软件时，请注明仓库地址和完整版本号。

## Download and install · 下载与安装

**Beta 11** · `0.1.0b11` · 2026-12-25 · ORCA 6.1.1 and 7.0.0

| Platform | Download | First launch · 首次使用 |
| --- | --- | --- |
| Windows x64 | [Portable ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Windows-x64-portable.zip) | Extract into a dedicated folder and open `OrcaView.exe`. 解压到独立目录后启动。 |
| macOS · Apple Silicon | [Disk image](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11.macOS-arm64.dmg) | Drag `OrcaView.app` to Applications. 将应用拖入“应用程序”。 |
| Linux x86-64 | [Portable tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Linux-x86_64.tar.gz) | Extract and run `./OrcaView` on a graphical desktop. 解压后在图形桌面环境下运行。 |

[SHA-256 checksums · 校验文件](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt) · [Language pack · 中文等语言包](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-01-Language-0.1.0b11.zip) · [Color pack · 元素配色包](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-02-Color-0.1.0b11.zip)

The desktop interface includes English. The optional language pack adds Simplified Chinese, Traditional Chinese, German and Japanese. The macOS app is ad hoc signed and has not been notarized by Apple.<br>
默认界面为英文。可选语言包提供简体中文、繁体中文、德语和日语。macOS 应用采用本地临时签名，未经 Apple 公证。

## Explore a calculation · 从结构到光谱

| Electrostatic potential · 分子静电势 | Electronic circular dichroism · 电子圆二色谱 |
| --- | --- |
| ![Electrostatic potential on the electron density surface of formaldehyde](images/formaldehyde-esp.png) | ![Electronic circular dichroism spectrum with individual transitions and a broadened curve](images/cd-spectrum.png) |

- **Design and input · 建模与输入** — Edit structures in 2D and 3D, set the charge, spin multiplicity, method and basis set, then preview the ORCA input. 在二维与三维视图中编辑分子，设置电荷、自旋多重度、方法和基组，预览输入文件。
- **Results · 结果分析** — Open an ORCA `.out` or `.log` file to inspect optimization steps, atomic charges and vibrational modes. 打开输出文件，逐步检查几何优化、原子电荷与振动模式。
- **Orbitals and spectra · 轨道与光谱** — View molecular orbitals from Molden or Cube files. Plot IR, Raman, UV–Vis, ECD or NMR data and export figures. 从 Molden 或 Cube 文件查看分子轨道，绘制并导出红外、拉曼、紫外可见、圆二色谱与核磁共振图。
- **Batch processing · 批处理** — Use the CLI for repeated input generation, local jobs and data export. 使用命令行批量生成输入、运行本地计算和导出结果。

**Running calculations** requires a separate ORCA installation. New projects and older projects without a saved target default to ORCA 6.1.1. For ORCA 7.0.0, choose **Target ORCA version** in Calculation settings or pass `--orca-version 7.0.0` on the command line. Select the matching ORCA executable.<br>
**运行计算** 需单独安装 ORCA。新建项目和未记录引擎版本的旧项目默认使用 ORCA 6.1.1。使用 7.0.0 时，请在计算设置或命令行选择相应版本并指定匹配的可执行文件。

## File opening and updates · 打开文件与升级

**Windows** — Right-click a supported file, choose **Open with → Choose another app**, select the extracted `OrcaView.exe`, then choose **Always**. Windows remembers the choice for each extension.<br>
右键单击支持的文件，选择 **打开方式 → 选择其他应用**，找到解压后的 `OrcaView.exe`，选择 **始终**。每种扩展名可单独设置。

Use **Help → Check for Updates…**. Before updating, close other OrcaView windows and keep personal projects and modified examples outside the installation folder. Beta 11 protects source files when exporting from multi-file projects and rechecks the installation path before replacing a portable copy.<br>
在 **帮助 → 检查更新…** 中升级。请先关闭其他实例，将个人项目和修改过的示例放在安装目录之外。从 Windows Beta 8 及更早版本升级时，若提示新版已安装但旧程序被占用，退出全部实例并重新打开新版即可重试清理。Beta 11 还加强了多源文件项目的导出保护和便携版安装路径检查。

- Beta 6 on the former feed can install [Beta 7](https://github.com/lightzfpwings/OrcaView-Releases/releases/tag/v0.1.0b7) first, then check again. 使用旧更新地址的 Beta 6 请先安装 Beta 7，再检查更新。
- For macOS through a55 and Windows through a42, install manually. macOS a55 及更早版本、Windows a42 及更早版本请手动安装。

## Project history and citation · 项目沿革与引用

[**All release dates and changes · 完整版本时间表与更新内容**](HISTORY.md)

Select a version for downloads and release notes. The [original timestamps](records/release-times.csv) include releases later restored to this repository. [Beta 5](https://github.com/lightzfpwings/OrcaView-Releases/releases/tag/v0.1.0b5) remains available on the older update channel.<br>
点击下表中的编号下载对应版本。GitHub 对恢复的版本显示重新上架时间，各版本的[原始发布时间](records/release-times.csv)和[第三方归档核对方法](HISTORY.md#gh-archive)可单独查阅。

| Series · 系列 | Release number · 版本号 |
| --- | --- |
| Alpha | [24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24) · [37](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a37) · [40](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a40) · [42](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a42) · [43](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a43) · [46](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a46) · [53](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a53) · [54](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a54) · [56](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a56) |
| Alpha | [57](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a57) · [58](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a58) · [61](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a61) · [63](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a63) · [65](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a65) · [66](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a66) · [70](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a70) · [73](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a73) · [75](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a75) |
| Alpha | [76](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a76) · [78](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a78) · [79](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a79) · [80](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a80) · [85](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a85) · [87](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a87) · [88](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a88) · [89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89) · [90](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a90) |
| Alpha | [91](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a91) · [92](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a92) · [93](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a93) · [94](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a94) · [95](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a95) · [96](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a96) · [97](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a97) · [98](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a98) · [99](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a99) |
| Beta | [1](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b1) · [2](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b2) · [3](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b3) · [4](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b4) · [5](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b5) · [6](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b6) · [7](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b7) · [8](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b8) · [9](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b9) · [10](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b10) · [11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) |

Please cite the version used in your work. 引用时请使用实际运行的版本及对应链接。

> lightzfpwings and OrcaView contributors (2026). *OrcaView* (version 0.1.0b11) [Computer software]. [GitHub release](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11).

## License · 许可

Copyright (c) 2026 lightzfpwings and OrcaView contributors. OrcaView's own software is distributed under the [MIT License](LICENSE). Retain the copyright and permission notices in copies or substantial portions of the software. Bundled dependencies retain their own licenses. ORCA is distributed separately.<br>
OrcaView 自有软件采用 [MIT 许可](LICENSE)。复制软件或其实质部分时请保留原版权和许可声明。随附的第三方组件沿用各自的许可。ORCA 计算引擎需另行获取。

[Qt, Open Babel and interpreter sources and notices](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources) · [FFmpeg and x264 sources and notices](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-ThirdParty-FFmpeg-0.1.0b11.zip)
