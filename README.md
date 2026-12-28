<img align="right" src="images/orcaview.png" width="100" alt="OrcaView icon">

# OrcaView by lightzfpwings

**Desktop GUI and command-line tools for ORCA quantum chemistry**<br>
**ORCA 量子化学图形界面与命令行工具**

> **OrcaView 于 2026 年 11 月 20 日首次发布** · **First released on 20 November 2026**<br>
> [Alpha 24 · 首发记录](HISTORY.md#first-release) · [Alpha 89 · GH Archive 公开记录（2026-12-01，UTC+8）](HISTORY.md#gh-archive) · [原始归档 · Raw archive](https://data.gharchive.org/2026-11-30-16.json.gz)

**OrcaView links ORCA results to molecular structures, input settings and the original log lines.** Build a molecule, prepare a calculation for ORCA 6.1.1 or 7.0.0, and follow a selected structure from an optimization or reaction path into the next calculation. The desktop interface and command line share the same project files.

**OrcaView 将 ORCA 的计算结果与分子结构、输入设置和原始日志行关联起来。** 你可以在同一项目中完成建模、准备输入、运行本地计算，也可以从优化曲线或反应路径中选取一帧，继续下一项计算。桌面界面和命令行共用同一套项目文件。

[**Download Beta 11 · 下载**](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) · [**Windows / macOS / Linux**](#download-and-install--下载与安装) · [**36 Alpha releases · 全部 Alpha**](HISTORY.md#alpha) · [**11 Beta releases · 全部 Beta**](HISTORY.md#beta) · [Cite · 引用](CITATION.cff) · [MIT](LICENSE)

![OrcaView Beta 11 Result workspace showing the water geometry, infrared spectrum, energies and source lines](images/beta11-water.png)

*In the bundled water example, the last optimization step and the final energy evaluation occupy different rows. The right panel shows the source line for each value.*<br>
*安装包中的水分子示例。最后一个优化步与最终能量评估分列显示，右侧列出每个数值对应的日志行号。*

## Download and install · 下载与安装

**Beta 11** · `0.1.0b11` · 2026-12-25 · **ORCA 6.1.1 / 7.0.0**

| Platform | Download | First launch · 首次使用 |
| --- | --- | --- |
| Windows x64 | [Portable ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Windows-x64-portable.zip) | Extract into a dedicated folder and open `OrcaView.exe`. 解压到独立目录后启动。 |
| macOS · Apple Silicon | [Disk image](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11.macOS-arm64.dmg) | Drag `OrcaView.app` to Applications. 将应用拖入“应用程序”。 |
| Linux x86-64 | [Portable tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Linux-x86_64.tar.gz) | Extract and run `./OrcaView` on a graphical desktop. 解压后在图形桌面环境下运行。 |

[SHA-256 checksums · 校验文件](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt) · [Language pack · 中文等语言包](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-01-Language-0.1.0b11.zip) · [Color pack · 元素配色包](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-02-Color-0.1.0b11.zip)

The packages include the desktop app, command line and 31 example files. Copy `Examples` to a writable location. You can build structures, prepare inputs and inspect existing results offline. **Running a new calculation requires a separate ORCA installation.**<br>
安装包包含桌面应用、命令行和 31 个示例文件。请将 `Examples` 复制到可写目录。建模、生成输入和分析已有结果均可离线完成。**运行新的量子化学计算需另行安装 ORCA。**

English is built in. The optional language pack adds Simplified Chinese, Traditional Chinese, German and Japanese. The macOS app is ad hoc signed and has not been notarized by Apple.<br>
默认界面为英文。语言包提供简体中文、繁体中文、德语和日语。macOS 应用采用本地临时签名，未经 Apple 公证。

## A first calculation to inspect · 用水分子示例读懂一条能量记录

1. Open `Examples/water-opt-freq.out` in **Result**. No calculation is needed.<br>
   打开 `Examples/water-opt-freq.out`，进入 **Result（结果）**。无需重新计算。
2. Select **E(SP)** and compare the last two records in the energy history. Double-click a point in **Optimization curve…** to inspect the corresponding geometry.<br>
   选中 **E(SP)**，对照能量表中的最后两条记录。打开 **Optimization curve…（优化曲线）**，双击曲线上的点即可查看对应结构。
3. Open **Vibrational modes…** to animate a mode, or use **Continue in Input** to prepare a follow-up job. Check the geometry, charge, multiplicity and method before running it.<br>
   点击 **Vibrational modes…（振动模式）** 查看振动动画，或选择 **Continue in Input（继续到输入）** 准备后续任务。运行前核对结构、电荷、自旋多重度和计算方法。

| Record in `water-opt-freq.out` · 计算记录 | Frame · 帧 | Energy · 能量 (Eₕ) | Log line · 日志行 |
| --- | ---: | ---: | ---: |
| Optimization step 4 · 第 4 步优化 | 4 | −76.321265664267 | 2196 |
| Final energy evaluation · 最终能量评估 | 5 | −76.321268537024 | 2941 |

Both energies round to −76.32127 Eₕ at five decimal places. Use the frame and log line to distinguish them. Frame numbers here refer to this example only.<br>
两条能量保留五位小数后均为 −76.32127 Eₕ。用帧编号和日志行号就能区分两次评估。表中的帧编号仅适用于这个示例。

## From structure to results · 从建模到结果分析

| Workspace · 工作区 | What you can do · 主要功能 |
| --- | --- |
| **Design**<br>分子设计 | Sketch in 2D, edit 3D coordinates and optimize a starting geometry with Open Babel. Import XYZ trajectories, MOL/SDF, MOL2 or PDB, retrieve RCSB PDB entries, or build finite biopolymer models.<br>独立保留二维草图与三维坐标，用 Open Babel 预优化初始结构。支持多帧 XYZ、MOL/SDF、MOL2、PDB、RCSB PDB 检索和有限长度生物分子建模。 |
| **Input**<br>输入准备 | Choose an ORCA version, method, basis, solvent and job type. Review the generated input, edit native blocks and save the input together with the selected geometry.<br>选择 ORCA 版本、方法、基组、溶剂和任务类型。可在预览中核对输入、编辑原生关键字块，并保存与结构对应的输入快照。 |
| **Result**<br>结果分析 | Inspect optimization steps, scans, NEB images and IRC points. Follow energies to log lines, map charges and spin populations onto atoms, and check SCF convergence, geometry convergence and imaginary frequencies separately.<br>逐帧查看优化、扫描、NEB 和 IRC 结果，定位原始能量行，将电荷与自旋布居映射到原子上，分别检查 SCF 收敛、结构收敛和虚频。 |
| **Orbitals**<br>轨道分析 | Open supported real-valued ORCA GBW files, Molden wavefunctions and Cube grids. View both orbital phases, compare atomic contributions, and map the electrostatic potential onto an electron-density surface.<br>读取支持的实值 GBW 波函数、Molden 文件及 Cube 网格。显示轨道正负相位，比较原子贡献，在电子密度等值面上绘制静电势。 |

**Local jobs and projects.** New jobs default to ORCA 6.1.1. Set **Target ORCA version** in Calculation settings or pass `--orca-version 7.0.0` for ORCA 7. Each local attempt has its own working directory. A `.oview.json` project tracks geometry revisions, atom identities, selected frames and input settings. Keep the original logs, wavefunctions and linked data alongside the project when moving it.<br>
**本地任务与项目。** 新任务默认使用 ORCA 6.1.1。运行 ORCA 7 时，请在计算设置中选择目标版本，或在命令行指定 `--orca-version 7.0.0`。每次运行使用独立目录。`.oview.json` 项目记录结构修订、原子标识、所选帧和输入设置。迁移项目时请一并保留原始日志、波函数和外部关联数据。

## Wavefunctions and spectra · 波函数与光谱

| Electrostatic potential · 分子静电势 | Electronic circular dichroism · 电子圆二色谱 |
| --- | --- |
| ![Electrostatic potential on the electron density surface of formaldehyde](images/formaldehyde-esp.png) | ![Electronic circular dichroism spectrum with individual transitions and a broadened curve](images/cd-spectrum.png) |

- **Orbital composition and bonding.** Compare eight partitioning methods, including Mulliken, Löwdin, Hirshfeld and Becke. Inspect spin channels and localized bonds. Evaluate density, its Laplacian, ELF and LOL from supported wavefunctions.<br>
  **轨道组成与成键。** 可比较 Mulliken、Löwdin、Hirshfeld、Becke 等八种轨道分解方案，检查自旋通道和局域成键，计算电子密度、密度拉普拉斯、电子局域函数（ELF）和局域轨道定位函数（LOL）。
- **Spectroscopy.** Inspect IR and Raman modes, UV–Vis absorption, signed VCD and ECD signals, and NMR shielding. Compare sticks with broadened curves, adjust line shapes and export figures or numerical data.<br>
  **光谱分析。** 查看红外、拉曼、紫外可见吸收、带符号的振动与电子圆二色谱，以及核磁屏蔽值。可比较棒谱与展宽曲线，调整线型并导出图片或数值。
- **Try the examples.** Open `Examples/Orbitals/formaldehyde.molden.input` for an electrostatic potential surface, `Examples/peroxide-uv-cd.out` for UV–Vis and ECD, or `Examples/water-nmr.out` for NMR.<br>
  **配套示例。** 上述文件分别演示甲醛静电势、过氧化氢吸收与圆二色谱，以及水分子的核磁屏蔽。

## Command line · 命令行

Run these commands from a writable directory containing `Examples`. In the examples, replace `orcaview` with the executable for your platform.<br>
请在含有 `Examples` 文件夹的可写目录执行。下文的 `orcaview` 代表对应平台的可执行文件。

| Windows PowerShell | macOS | Linux |
| --- | --- | --- |
| `.\OrcaView.exe` | `/Applications/OrcaView.app/Contents/MacOS/OrcaView` | `./OrcaView` |

**Trace and export the water example · 追溯并导出水分子示例**

```sh
orcaview results Examples/water-opt-freq.out --frames
orcaview results Examples/water-opt-freq.out --optimization --format csv -o energy.csv
orcaview results Examples/water-opt-freq.out --frame 5 --format xyz -o final.xyz
orcaview curve Examples/water-opt-freq.out opt.pdf --kind optimization --relative
```

**Prepare a new input, then analyze existing data · 准备新输入并分析已有数据**

```sh
orcaview project Examples/water.xyz --method B3LYP --basis def2-SVP --job OPT --cores 4 --orca-version 7.0.0 -o water.oview.json
orcaview preview water.oview.json -o water.inp
orcaview spectrum Examples/water-raman.out --table ir --format curve --fwhm 18 -o ir.csv
orcaview wavefunction composition Examples/Orbitals/OH.molden.input --orbital HOMO --spin beta --method lowdin
```

<details>
<summary><strong>Advanced workflows · 进阶工作流与五点键长扫描</strong></summary>

Beta 11 includes 101 command-line operations, including 49 preparation recipes under `workflow prepare`. These cover scans, NEB-TS, excited states, active spaces, QM/MM, solvation and spectroscopy. Some workflows require additional programs or files. The following command prepares five O–H distances from 0.96 to 1.16 Å. Review the input before running ORCA.

Beta 11 提供 101 个末级命令，其中 `workflow prepare` 包含 49 个工作流模板，涵盖扫描、NEB-TS、激发态、活性空间、QM/MM、溶剂化和光谱。部分工作流需要额外程序或文件。以下命令为 O–H 键生成 0.96 至 1.16 Å 的五点扫描输入，运行前请核对。

```sh
orcaview workflow prepare scan Examples/water.xyz --coordinate bond --atoms 1,2 --start 0.96 --stop 1.16 --steps 5 --method HF --basis STO-3G --cores 1 -o water-scan
orcaview workflow prepare --help
orcaview wavefunction --help
```

</details>

## Validation and scope · 验证与适用范围

The Beta 11 input checks generated **29,082 input variants** across **1,212 method and job combinations** from **564 presets**. These checks cover input generation. Separate acceptance tests ran eight workflows with each of ORCA 6.1.1 and 7.0.0. A normal process exit alone does not establish electronic or geometric convergence.<br>
Beta 11 的输入检查覆盖 **564 个预设、1,212 个方法与任务组合、29,082 组生成输入**。上述数字统计输入生成检查。另用 ORCA 6.1.1 和 7.0.0 分别完成 8 项实算验收。程序正常退出后仍应检查电子结构与几何优化是否收敛。

The input catalog was checked against the ORCA 6.1.1 documentation. Support for ORCA 7.0.0 covers version selection and tested workflows. For unsupported orbital layouts, use a matching `orca_2mkl` build or supply a Molden file. The molecular tools are intended for finite systems.<br>
输入目录按 ORCA 6.1.1 文档核对。ORCA 7.0.0 支持目标版本选择和已验证的工作流。如遇不支持的轨道文件布局，请使用对应版本的 `orca_2mkl` 或提供 Molden 文件。分子分析面向有限体系。

## File opening and updates · 打开文件与升级

**Windows.** Right-click a supported file, choose **Open with → Choose another app**, select the extracted `OrcaView.exe` and choose **Always**. Windows remembers each extension separately.<br>
**Windows 文件关联。** 右键单击支持的文件，选择 **打开方式 → 选择其他应用**，找到解压后的 `OrcaView.exe` 并选择 **始终**。每种扩展名可单独设置。

Use **Help → Check for Updates…**. For Beta 6, macOS Alpha 55 and earlier, or Windows Alpha 42 and earlier, [download the current package manually](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11). Close other instances and keep personal work outside the installation folder.<br>
使用 **帮助 → 检查更新…**。Beta 6、macOS Alpha 55 及更早版本、Windows Alpha 42 及更早版本请[手动下载新版](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11)。升级前关闭其他实例，将个人项目保存在安装目录外。

## Project history and citation · 项目沿革与引用

This is the official download repository for **[lightzfpwings/OrcaView](https://github.com/lightzfpwings/OrcaView)**. For release dates, see the [version history](HISTORY.md), [original timestamps](records/release-times.csv) and [GH Archive verification](HISTORY.md#gh-archive). GitHub displays the new posting date on restored pages.<br>
本项目由 **lightzfpwings** 维护，与其他账户下的同名项目相互独立。恢复上架的页面显示恢复时间，各版原始发布时间见[完整版本沿革](HISTORY.md)、[时间对照表](records/release-times.csv)和[归档核验说明](HISTORY.md#gh-archive)。

| Series · 系列 | Release number · 版本号 |
| --- | --- |
| Alpha | [24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24) · [37](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a37) · [40](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a40) · [42](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a42) · [43](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a43) · [46](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a46) · [53](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a53) · [54](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a54) · [56](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a56) |
| Alpha | [57](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a57) · [58](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a58) · [61](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a61) · [63](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a63) · [65](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a65) · [66](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a66) · [70](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a70) · [73](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a73) · [75](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a75) |
| Alpha | [76](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a76) · [78](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a78) · [79](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a79) · [80](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a80) · [85](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a85) · [87](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a87) · [88](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a88) · [89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89) · [90](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a90) |
| Alpha | [91](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a91) · [92](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a92) · [93](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a93) · [94](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a94) · [95](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a95) · [96](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a96) · [97](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a97) · [98](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a98) · [99](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a99) |
| Beta | [1](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b1) · [2](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b2) · [3](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b3) · [4](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b4) · [5](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b5) · [6](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b6) · [7](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b7) · [8](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b8) · [9](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b9) · [10](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b10) · [11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) |

Please cite the [version you used](CITATION.cff). For a [bug report](https://github.com/lightzfpwings/OrcaView/issues), include the OrcaView version, operating system, ORCA version if relevant, and a minimal example cleared of private data.<br>
引用时请注明[实际使用的版本](CITATION.cff)和下载地址。[反馈问题](https://github.com/lightzfpwings/OrcaView/issues)时请附软件版本、操作系统、相关的 ORCA 版本和去除私密信息的最小示例。

> lightzfpwings and OrcaView contributors (2026). *OrcaView* (version 0.1.0b11) [Computer software]. [GitHub release](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11).

## License · 许可

Copyright (c) 2026 lightzfpwings and OrcaView contributors. OrcaView's own software is distributed under the [MIT License](LICENSE). Retain the copyright and permission notices in copies or substantial portions of the software. Bundled dependencies retain their own licenses. ORCA is distributed separately.<br>
OrcaView 自有软件采用 [MIT 许可](LICENSE)。复制软件或其实质部分时请保留原版权和许可声明。随附的第三方组件沿用各自的许可。ORCA 计算引擎需另行获取。

[Qt, Open Babel and interpreter sources and notices](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources) · [FFmpeg and x264 sources and notices](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-ThirdParty-FFmpeg-0.1.0b11.zip)
