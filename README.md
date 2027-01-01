<img align="right" src="images/orcaview.png" width="88" alt="OrcaView">

# OrcaView by lightzfpwings

**[English guide](README.en.md)　·　[简体中文指南](README.zh-CN.md)**　·　[Releases](https://github.com/lightzfpwings/OrcaView/releases)　·　[History](HISTORY.md)　·　[版本沿革](HISTORY.zh-CN.md)

**A desktop app and command-line toolkit for ORCA quantum chemistry.** Prepare a calculation, trace an energy back to its geometry and log line, then use that geometry for your next job.

**ORCA 量子化学桌面应用与命令行工具。** 从分子建模、准备输入到结果分析，选中一条能量记录即可查看对应结构和日志行，并从该结构继续计算。

> **First released on 20 November 2026 · OrcaView 于 2026 年 11 月 20 日首次发布**<br>
> [Alpha 24 · 首发记录](HISTORY.md#first-release)　·　[GH Archive · Alpha 89 · 1 Dec 2026](HISTORY.md#gh-archive)　·　[原始归档](https://data.gharchive.org/2026-11-30-16.json.gz)　·　[中文核验](HISTORY.zh-CN.md#gh-archive)

[![Zenodo DOI 10.5281/zenodo.25721187](https://zenodo.org/badge/DOI/10.5281/zenodo.25721187.svg)](https://doi.org/10.5281/zenodo.25721187)　**Beta 11 reproducibility data · 复现数据**

## Download and install · 下载与安装

**[Beta 11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11)**　`0.1.0b11`　·　25 Dec 2026　·　ORCA 6.1.1 / 7.0.0

| Windows x64 | macOS · Apple Silicon | Linux x86-64 |
| :---: | :---: | :---: |
| **[Portable ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Windows-x64-portable.zip)** | **[Disk image · DMG](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11.macOS-arm64.dmg)** | **[Portable tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Linux-x86_64.tar.gz)** |
| Extract and open `OrcaView.exe` | Drag `OrcaView.app` to Applications | Extract and run `./OrcaView` |

[SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt)　·　[Languages · 语言包](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-01-Language-0.1.0b11.zip)　·　[Colors · 配色包](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-02-Color-0.1.0b11.zip)　·　[Install & update](README.en.md#installation)　·　[安装与更新](README.zh-CN.md#安装与更新)

**Try the water example · 水分子示例**　[Follow the steps](README.en.md#inspect-a-water-calculation) · [操作步骤](README.zh-CN.md#读懂水分子计算结果)

Open `Examples/water-opt-freq.out` and select **E(SP)** to trace each energy to its geometry and log line.<br>打开示例文件后选择 **E(SP)**，即可查看各条能量对应的结构与日志行。

![OrcaView Beta 11 showing a water molecule, its IR spectrum and the log lines for each energy](images/beta11-water.png)

**Install ORCA separately to run new calculations.** You can build molecules, prepare inputs and analyze existing files offline.<br>
建模、生成输入和分析已有文件均可离线完成。运行新计算需另行安装 ORCA。

## Explore OrcaView · 使用指南

| Task | English | 简体中文 |
| --- | --- | --- |
| Design → Input | [Build a structure and prepare a job](README.en.md#prepare-a-calculation) | [分子建模与准备输入](README.zh-CN.md#准备计算) |
| Result | [Follow an optimization or reaction path](README.en.md#results-and-reaction-paths) | [分析优化与反应路径](README.zh-CN.md#结果与反应路径) |
| Orbitals | [Map electrostatic potential and inspect bonding](README.en.md#orbitals-and-wavefunctions) | [分析轨道、成键与静电势](README.zh-CN.md#轨道与波函数) |
| Spectra | [Explore IR, Raman, UV–Vis, ECD and NMR](README.en.md#spectra) | [查看振动、电子光谱与核磁数据](README.zh-CN.md#光谱) |
| CLI | [Export data and prepare workflows](README.en.md#command-line) | [命令行与批处理](README.zh-CN.md#命令行) |

## Project history and citation · 项目沿革与引用

[11 Beta releases](HISTORY.md#beta)　·　[36 Alpha releases](HISTORY.md#alpha)　·　[全部版本与原始时间](HISTORY.zh-CN.md)　·　[CSV](records/release-times.csv)

<details>
<summary>Choose a version · 按版本号下载</summary>

| Series | Release number · 版本号 |
| --- | --- |
| Beta | [11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) · [10](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b10) · [9](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b9) · [8](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b8) · [7](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b7) · [6](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b6) · [5](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b5) · [4](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b4) · [3](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b3) |
| Beta | [2](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b2) · [1](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b1) |
| Alpha | [99](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a99) · [98](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a98) · [97](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a97) · [96](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a96) · [95](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a95) · [94](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a94) · [93](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a93) · [92](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a92) · [91](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a91) |
| Alpha | [90](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a90) · [89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89) · [88](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a88) · [87](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a87) · [85](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a85) · [80](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a80) · [79](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a79) · [78](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a78) · [76](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a76) |
| Alpha | [75](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a75) · [73](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a73) · [70](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a70) · [66](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a66) · [65](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a65) · [63](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a63) · [61](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a61) · [58](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a58) · [57](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a57) |
| Alpha | [56](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a56) · [54](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a54) · [53](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a53) · [46](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a46) · [43](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a43) · [42](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a42) · [40](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a40) · [37](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a37) · [24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24) |

</details>

**Cite the version you used · 请引用实际使用的版本**<br>
lightzfpwings and OrcaView contributors (2026). *OrcaView* (0.1.0b11) [Computer software]. [GitHub release](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11). [Citation metadata](CITATION.cff)

**ChemRxiv preprint · 预印本**<br>
Zhang, F., & Guo, Z. (2026). *OrcaView: Linking ORCA Calculations to Molecular Geometries and Offline Wavefunction Analysis* (Version 1) [Preprint]. ChemRxiv. [10.26434/chemrxiv.15015339/v1](https://doi.org/10.26434/chemrxiv.15015339/v1)

**Beta 11 dataset · 配套数据集**　[Zenodo](https://doi.org/10.5281/zenodo.25721187)　·　[BibTeX](https://zenodo.org/records/25721187/export/bibtex)　·　[All archive versions · 全部归档版本](https://doi.org/10.5281/zenodo.25721186)

**lightzfpwings/OrcaView** is independent of other projects with the same name. 本项目与其他账户下的同名项目相互独立。

[Report an issue · 反馈问题](https://github.com/lightzfpwings/OrcaView/issues)　·　[Third-party licenses and sources](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources)　·　[FFmpeg / x264](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-ThirdParty-FFmpeg-0.1.0b11.zip)

© 2026 lightzfpwings and OrcaView contributors · [MIT License](LICENSE)
