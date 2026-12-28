# OrcaView release history · 版本沿革

[Alpha](#alpha) · [Beta](#beta) · [首发记录 · First release](#first-release) · [GH Archive](#gh-archive) · [原始时间 · CSV](records/release-times.csv) · [All releases · 全部发行版](https://github.com/lightzfpwings/OrcaView/releases) · [MIT License](LICENSE)

Times are in UTC+8. Select a version for downloads and release notes. [Download the release timeline](records/release-times.csv) to compare the original and current GitHub release IDs and publication times.<br>
表中列出各版最早的 GitHub 发布时间（UTC+8）。点击版本号查看下载和更新说明。仅列出实际发布的版本，因此 Alpha 编号有间隔。

## First release

**OrcaView 于 2026 年 11 月 20 日 17:50:03（UTC+8）首次发布。** 首版为 [Alpha 24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24)。项目保留的原始 GitHub Release 编号为 `452511092`，其 `published_at` 为 `2026-11-20T09:50:03Z`。当日的发布检查还记录了对 Windows ZIP 文件头的匿名读取。

**OrcaView first shipped as Alpha 24 on 20 November 2026 at 17:50:03 UTC+8.** The project retains the original GitHub release record, ID `452511092`, and a same-day check that read the Windows ZIP header without signing in.

## GH Archive

[GH Archive](https://www.gharchive.org/) 独立保存了后续版本 [Alpha 89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89) 的公开发布事件，时间为 **2026 年 12 月 1 日 00:04:18（UTC+8）**。11 月 20 日的首发日期来自上方的 Alpha 24 原始记录。

GH Archive independently recorded the later **Alpha 89** release at **00:04:18 UTC+8 on 1 December 2026**. The November first-release date comes from the Alpha 24 record above.

1. [下载小时归档 · Download the hourly archive](https://data.gharchive.org/2026-11-30-16.json.gz)。解压后搜索事件编号 `21751198433`。Find that ID in the decompressed file and compare it with the [exact event line · 事件原文](records/21751198433.json).
2. 核对仓库和事件字段。Check `repo.name = lightzfpwings/OrcaView`, `type = ReleaseEvent`, `public = true` and `payload.action = published`. [GitHub 事件说明 · Event fields](https://docs.github.com/en/rest/using-the-rest-api/github-event-types#releaseevent)
3. 原始发布编号为 `463607641`，标签为 `v0.1.0a89`，UTC 时间为 `2026-11-30T16:04:18Z`。按文件名比对，全部 7 个附件的大小和 SHA-256 均与[恢复页的 GitHub 记录](https://api.github.com/repos/lightzfpwings/OrcaView/releases/500385430)一致。Compare `payload.release.assets` with the restored release's `assets` by filename. All seven sizes and SHA-256 digests match.

## Restored downloads · 历史下载

GitHub shows the date each download page went live in this repository. All 36 Alpha releases and Beta 1–4 were restored on 28 December 2026. Beta 5 and Beta 6 also appeared earlier on other release pages. The tables below retain the original times.<br>
GitHub 显示当前下载页的发布时间。36 个 Alpha 版和 Beta 1 至 4 于 2026 年 12 月 28 日恢复下载。Beta 5 和 Beta 6 此前也有更早的发布记录。以下表格保留各版本的原始时间。原附件名称和内容均保留，安装程序请从 **Assets** 下载。

## Alpha

| Version · 版本 | Original release · 原发行时间 | Highlights · 主要变化 | SHA-256 |
| --- | --- | --- | --- |
| [0.1.0a24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24) | 2026-11-20 17:50:03 | Molecular structures, inputs and ORCA results<br>分子结构、输入与计算结果 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a24/SHA256SUMS.txt) |
| [0.1.0a37](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a37) | 2026-11-21 16:42:00 | Molecule design in 2D and 3D<br>二维与三维分子设计 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a37/SHA256SUMS.txt) |
| [0.1.0a40](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a40) | 2026-11-22 01:33:24 | Chinese typography on Windows<br>Windows 中文显示 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a40/SHA256SUMS.txt) |
| [0.1.0a42](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a42) | 2026-11-23 21:39:49 | Separate 2D sketches and 3D geometry<br>独立的二维草图与三维几何 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a42/SHA256SUMS.txt) |
| [0.1.0a43](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a43) | 2026-11-23 22:38:28 | Single-file Windows app<br>Windows 单文件程序 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a43/SHA256SUMS.txt) |
| [0.1.0a46](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a46) | 2026-11-24 11:32:35 | Structure figures and spectral broadening<br>结构图与光谱展宽 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a46/SHA256SUMS.txt) |
| [0.1.0a53](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a53) | 2026-11-25 11:02:30 | Element colors and interface languages<br>元素配色与界面语言 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a53/SHA256SUMS.txt) |
| [0.1.0a54](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a54) | 2026-11-25 14:27:17 | Atom and bond editing<br>原子与化学键编辑 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a54/SHA256SUMS.txt) |
| [0.1.0a56](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a56) | 2026-11-25 19:28:07 | Editable ORCA input preview<br>可编辑的 ORCA 输入预览 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a56/SHA256UMS.txt) |
| [0.1.0a57](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a57) | 2026-11-25 21:07:12 | Spectrum image export<br>光谱图片导出 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a57/SHA256UMS.txt) |
| [0.1.0a58](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a58) | 2026-11-26 10:46:26 | Calculation sidebar fixes<br>计算侧栏修复 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a58/SHA256UMS.txt) |
| [0.1.0a61](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a61) | 2026-11-26 15:38:21 | Atomic populations and NMR<br>原子布居与核磁共振 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a61/SHA256UMS.txt) |
| [0.1.0a63](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a63) | 2026-11-26 16:44:07 | Molecular fragments and hydrogen bonds<br>分子片段与氢键 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a63/SHA256UMS.txt) |
| [0.1.0a65](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a65) | 2026-11-26 23:12:17 | Optimization curves and vibrational modes<br>优化曲线与振动模式 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a65/SHA256UMS.txt) |
| [0.1.0a66](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a66) | 2026-11-26 23:47:14 | Atomic charge labels<br>原子电荷标注 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a66/SHA256UMS.txt) |
| [0.1.0a70](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a70) | 2026-11-27 01:06:44 | Protein and DNA design<br>蛋白质与 DNA 设计 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a70/SHA256UMS.txt) |
| [0.1.0a73](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a73) | 2026-11-27 11:49:12 | Molecular orbitals<br>分子轨道 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a73/SHA256UMS.txt) |
| [0.1.0a75](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a75) | 2026-11-27 16:22:39 | Offline GBW conversion and smoother orbitals<br>离线 GBW 转换与轨道平滑 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a75/SHA256UMS.txt) |
| [0.1.0a76](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a76) | 2026-11-27 19:26:36 | Natural orbitals and decomposition<br>自然轨道与轨道分解 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a76/SHA256UMS.txt) |
| [0.1.0a78](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a78) | 2026-11-27 21:40:31 | Orbital surfaces and molecular depth<br>轨道表面与分子景深 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a78/SHA256UMS.txt) |
| [0.1.0a79](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a79) | 2026-11-28 00:13:22 | Faster orbital surfaces and analysis<br>轨道绘制与分析提速 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a79/SHA256UMS.txt) |
| [0.1.0a80](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a80) | 2026-11-28 02:19:01 | Windows icons and taskbar<br>Windows 图标与任务栏 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a80/SHA256UMS.txt) |
| [0.1.0a85](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a85) | 2026-11-29 11:41:44 | Electrostatic surfaces and wavefunction analysis<br>静电势表面与波函数分析 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a85/SHA256UMS.txt) |
| [0.1.0a87](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a87) | 2026-11-29 22:58:01 | Application icon and solvent names<br>应用图标与溶剂名称 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a87/SHA256UMS.txt) |
| [0.1.0a88](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a88) | 2026-11-30 21:30:04 | GPU interaction<br>GPU 交互加速 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a88/SHA256UMS.txt) |
| [0.1.0a89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89) | 2026-12-01 00:04:18 | XYZ trajectories and optimization steps<br>XYZ 轨迹与优化步 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a89/SHA256UMS.txt) |
| [0.1.0a90](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a90) | 2026-12-01 20:57:57 | IRC and NEB-TS trajectories<br>IRC 与 NEB-TS 轨迹 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a90/SHA256UMS.txt) |
| [0.1.0a91](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a91) | 2026-12-01 22:45:48 | New tasks from selected frames<br>从选中帧继续计算 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a91/SHA256UMS.txt) |
| [0.1.0a92](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a92) | 2026-12-02 01:47:57 | Windows update cleanup<br>Windows 更新清理 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a92/SHA256UMS.txt) |
| [0.1.0a93](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a93) | 2026-12-02 11:38:49 | Opening XYZ and ORCA outputs in Result<br>在结果页打开 XYZ 与 ORCA 输出 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a93/SHA256UMS.txt) |
| [0.1.0a94](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a94) | 2026-12-02 14:13:38 | Frequency groups and initial orientation<br>频率分组与初始视角 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a94/SHA256UMS.txt) |
| [0.1.0a95](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a95) | 2026-12-02 14:35:56 | Numeric controls and vibration display<br>数值控件与振动显示 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a95/SHA256UMS.txt) |
| [0.1.0a96](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a96) | 2026-12-03 01:48:16 | Protein and DNA backbone views<br>蛋白质与 DNA 骨架显示 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a96/SHA256UMS.txt) |
| [0.1.0a97](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a97) | 2026-12-03 13:41:15 | Running structured and native ORCA inputs<br>运行结构化与原生 ORCA 输入 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a97/SHA256UMS.txt) |
| [0.1.0a98](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a98) | 2026-12-03 15:31:14 | Faster CLI startup and canvas rendering<br>命令行启动与画布绘制提速 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a98/SHA256UMS.txt) |
| [0.1.0a99](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a99) | 2026-12-03 18:11:16 | Windows file associations and structure imports<br>Windows 文件关联与结构导入 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a99/SHA256UMS.txt) |

## Beta

| Version · 版本 | Original release · 原发行时间 | Highlights · 主要变化 | SHA-256 |
| --- | --- | --- | --- |
| [0.1.0b1](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b1) | 2026-12-03 21:01:57 | View controls and rotation<br>视角与旋转控件 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/SHA256UMS.txt) |
| [0.1.0b2](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b2) | 2026-12-04 00:08:06 | Interaction with large proteins and DNA<br>大型蛋白质与 DNA 结构交互 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b2/SHA256UMS.txt) |
| [0.1.0b3](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b3) | 2026-12-04 01:45:36 | Result columns and property details<br>结果表格与性质详情 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b3/SHA256UMS.txt) |
| [0.1.0b4](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b4) | 2026-12-05 13:06:49 | Opening large ORCA logs<br>大型 ORCA 日志与读取进度 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b4/SHA256UMS.txt) |
| [0.1.0b5](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b5) | 2026-12-07 21:10:57 | ORCA 6.1.1 workflows and multiscale modelling<br>ORCA 6.1.1 工作流与多尺度建模 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b5/SHA256UMS.txt) |
| [0.1.0b6](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b6) | 2026-12-07 23:45:07 | Public downloads and update channel<br>公开下载与更新渠道 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b6/SHA256UMS.txt) |
| [0.1.0b7](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b7) | 2026-12-08 14:58:03 | Unified update checks<br>统一更新入口 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b7/SHA256UMS.txt) |
| [0.1.0b8](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b8) | 2026-12-11 19:15:23 | ORCA 6.1.1 and 7.0.0 support<br>兼容 ORCA 6.1.1 与 7.0.0 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b8/SHA256UMS.txt) |
| [0.1.0b9](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b9) | 2026-12-12 10:55:02 | Windows update cleanup<br>Windows 升级后清理 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b9/SHA256UMS.txt) |
| [0.1.0b10](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b10) | 2026-12-13 13:04:33 | Input, export and orbital analysis<br>输入、导出与轨道分析 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/SHA256UMS.txt) |
| [0.1.0b11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) | 2026-12-25 13:24:11 | Windows file opening and export safeguards<br>Windows 打开方式与导出保护 | [校验](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt) |

[Back to OrcaView · 返回项目主页](README.md) · [Third-party sources · 第三方源码与许可](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources)
