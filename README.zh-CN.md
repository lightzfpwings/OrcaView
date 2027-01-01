<img align="right" src="images/orcaview.png" width="80" alt="OrcaView">

# OrcaView 量子化学计算与结果分析指南

[English](README.en.md) · **简体中文**　|　[首页](README.md) · [下载 Beta 11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) · [全部版本](HISTORY.zh-CN.md)

OrcaView 为 ORCA 量子化学计算提供桌面界面和命令行工具。双击优化曲线上的一个点，就能对照查看该步的分子结构、能量、收敛条件和原始日志行。你可以从这个结构继续计算，也可以导出坐标和结果表格，用脚本进一步分析。

桌面与命令行共用同一套项目文件。**无需运行 ORCA 即可完成本页的示例。** 如需进行新的量子化学计算，请另行安装 ORCA。

[安装](#安装与更新) · [水分子示例](#读懂水分子计算结果) · [输入](#准备计算) · [结果](#结果与反应路径) · [轨道](#轨道与波函数) · [光谱](#光谱) · [命令行](#命令行) · [验证](#验证范围) · [引用](#引用与反馈)

## 安装与更新

**Beta 11** · `0.1.0b11` · 2026 年 12 月 25 日 · [发行说明与附件](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11)

| 平台 | 下载 | 首次启动 |
| --- | --- | --- |
| Windows x64 | [便携 ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Windows-x64-portable.zip) | 将整个压缩包解压到独立目录，保留同目录中的 `Examples`，打开 `OrcaView.exe`。 |
| macOS · Apple Silicon | [DMG 磁盘映像](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11.macOS-arm64.dmg) | 打开 DMG，将 `OrcaView.app` 拖入“应用程序”，并将 `Examples` 复制到可写目录。应用采用本地临时签名，未经 Apple 公证。 |
| Linux x86-64 | [便携 tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Linux-x86_64.tar.gz) | 在图形桌面下解压，在解压目录运行 `./OrcaView`。Qt 需要系统提供图形及桌面库。 |

三个安装包均含桌面应用、命令行工具和 31 个示例文件。请在 **Assets** 中选择对应平台的安装包。GitHub 自动生成的 **Source code** 压缩包保存的是下载仓库在该标签下的内容。下载后请对照同版 [`SHA256UMS.txt`](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt) 校验文件。

<details>
<summary>核对下载文件、设置 Windows 默认应用或安装扩展</summary>

- **校验文件。** 在下载目录中运行对应命令，核对清单中同名文件的完整摘要。

  | 系统 | 命令 |
  | --- | --- |
  | PowerShell | `Get-FileHash -Algorithm SHA256 .\OrcaView-0.1.0b11-Windows-x64-portable.zip` |
  | macOS | `shasum -a 256 OrcaView-0.1.0b11.macOS-arm64.dmg` |
  | Linux | `sha256sum OrcaView-0.1.0b11-Linux-x86_64.tar.gz` |

- **Windows 默认应用。** 右键单击支持的文件，选择 **打开方式 → 选择其他应用**，找到解压后的 `OrcaView.exe`，选择 **始终**。也可先在 **帮助 → Windows 默认应用…** 注册候选程序，再到 Windows 设置中逐项指定默认值。
- **切换语言。** 内置界面为英文。解压[语言包](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-01-Language-0.1.0b11.zip)，打开 **View → Interface language…**，选择解压后的 `languages` 文件夹，选取简体中文、繁体中文、德语或日语，保存并重启。请保留这个文件夹。
- **元素配色。** 解压[配色包](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-02-Color-0.1.0b11.zip)，打开 **视图 → 分子外观…**，导入 `colors` 中的一个 JSON 文件并保存。

</details>

**升级。** 将项目保存在安装目录之外，关闭其他实例，选择 **帮助 → 检查更新…**。替换前请核对安装位置，并另存修改过的示例。**所有平台的 Beta 6、Windows Alpha 42 及更早版本、macOS Alpha 55 及更早版本**请手动下载安装新版。

## 读懂水分子计算结果

1. 打开 `Examples/water-opt-freq.out`，进入 **Result（结果）**。选择 **E(SP)** 查看能量记录。
2. 对比第 4 个优化步和最终能量评估。两条能量取到小数点后五位都是 **−76.32127 Eₕ**，通过帧编号和日志行号可以区分。
3. 打开 **优化曲线…**，双击一个点查看几何结构。选择有编号的优化步，对照梯度、位移和相应的收敛阈值。
4. 打开 **振动模式…** 查看简正模式动画，或选择 **在 Input 中继续** 来准备新任务。提交前核对恢复的结构、电荷、多重度和方法。

![水分子计算结果，右侧显示能量及对应行号，左下为红外光谱](images/beta11-water.png)

| 计算记录 | 帧 | 能量（Eₕ） | 日志行号 |
| --- | ---: | ---: | ---: |
| 第 4 步优化 | 4 | −76.321265664267 | 2196 |
| 最终能量评估 | 5 | −76.321268537024 | 2941 |

帧编号仅适用于这个示例。单独的最终能量评估没有新一组几何优化判据。

## 准备计算

**在 Design 中建模。** 绘制二维草图、编辑三维坐标，或使用 Open Babel 预优化初始构型。二维草图与三维坐标可分别保留。还可以组装分子片段、查看氢键、构建蛋白质或 DNA，以及从 RCSB PDB 下载结构。

![Design 中水二聚体的二维草图、三维模型与氢键](images/beta11-design.png)

**在 Input 中设置计算。** 打开 `Examples/water.xyz` 并切换到 **Input（输入）**。选择电荷、多重度、方法、基组、溶剂和任务类型。在可编辑的 ORCA 输入预览中核对关键字及原生输入块，按实际机器配置设置核数和每个进程的内存。可导出 `.inp` 或保存 `.oview.json` 项目。

**匹配引擎版本。** 新任务默认使用 ORCA 6.1.1。运行 7.0.0 时，请在计算设置中更改 **目标 ORCA 版本**，或使用 `--orca-version 7.0.0`。本地运行时，通过 `run` 命令指定对应的 ORCA 可执行文件。每次运行均有独立目录保存输入、输出和运行状态。项目记录几何修订、原子标识、所选帧和输入设置。迁移项目时请保留原始日志、波函数和配套文件。

## 结果与反应路径

| 打开的文件或数据 | 操作与注意事项 |
| --- | --- |
| 单帧 XYZ 或 ORCA `.out` / `.log` | 在 **Result** 中查看几何结构和已读取的性质。分别检查程序是否正常结束、SCF 是否收敛及结构优化是否收敛。中断的任务也可能留下可用的结构帧。 |
| 多帧 XYZ、扫描、IRC 或 NEB 轨迹 | 逐步查看结构帧、扫描点或路径图像。比较所选点的结构和能量，选择 **用此帧开始新任务** 打开独立输入窗口。 |
| `Examples/hydroxyl-populations.out` | 打开 **原子布居…**，选择日志中的电荷或自旋数据，使用标签、原子颜色或二者同时显示。比较不同结构时可保存并共用同一色标。 |
| MOL、SDF、MOL2、PDB、mmCIF、RDKit JSON 或 CommonChem | 编辑前确认分子记录和几何坐标。获取在线结构时，选择 **文件 → 下载 PDB 或 DNA…**，并保留下载的原件。 |

若同一日志包含多项计算，先选中目标作业，再记录对应的原始行号，尤其要留意重复的步编号。判断虚频时应结合目标驻点的类型和振动方向。

## 轨道与波函数

![甲醛电子密度等值面上的分子静电势](images/formaldehyde-esp.png)

打开 `Examples/Orbitals/formaldehyde.molden.input`。在 **Orbitals（轨道）→ 波函数分析…** 中选择电子密度等值面上的静电势，使用同一色标比较氧端和氢端。可将表面导出为 PLY，将标量场导出为 Gaussian Cube。

- **轨道。** 选择自旋通道和轨道，固定等值面数值后比较正负相位。用 `Examples/Orbitals/OH.molden.input` 体验开壳层体系，用 `Examples/Orbitals/water-homo.cube` 查看网格数据。
- **组成与成键。** 八种分解方案为 Mulliken、Löwdin、SCPA、Stout–Politzer、Bickelhaupt、NAO、Hirshfeld 和 Becke。可选方法取决于输入数据。使用合适的波函数可检查局域成键、电子密度、自旋密度、密度拉普拉斯、ELF 和 LOL。
- **文件支持。** 内置读取器支持部分实值 ORCA GBW、QRO、UNO、UNSO 和 UCO 数据。其他布局可使用匹配版本的 `orca_2mkl` 或对应的 Molden 文件。仅有一个标量 Cube 时，有些波函数分析功能不能使用。

## 光谱

![含正负跃迁和展宽曲线的电子圆二色谱](images/cd-spectrum.png)

| `Examples` 下的示例 | 练习内容 |
| --- | --- |
| `water-raman.out` | 比较红外和拉曼强度。选择频率组，在具有匹配结构和位移向量时播放振动。 |
| `peroxide-uv-cd.out` | 对比紫外可见吸收与电子圆二色谱（ECD），查看展宽前后各条跃迁的符号。 |
| `water-nmr.out` | 查看不同原子核的屏蔽值。如需换算为化学位移，请记录所用参考值。 |

对包含振动圆二色谱（VCD）的结果，可检查各条信号的正负贡献。调整线型和展宽后，同时导出图片和数值，注明单位及展宽参数。

## 命令行

将 `Examples` 复制到一个新的可写目录，在该目录执行以下命令。请将 `orcaview` 换成对应平台的实际可执行文件路径。表中的 Windows 和 Linux 路径假定程序位于当前目录，其他情况请填写完整路径。PowerShell 中若可执行文件路径加了引号，请在引号前加 `&`。

| Windows PowerShell | macOS | Linux |
| --- | --- | --- |
| `.\OrcaView.exe` | `/Applications/OrcaView.app/Contents/MacOS/OrcaView` | `./OrcaView` |

### 追溯能量并导出选中结构

第一条命令列出水分子示例的五帧。其余三条分别生成优化记录表、最终几何结构和相对能量曲线。

```sh
orcaview results Examples/water-opt-freq.out --frames
orcaview results Examples/water-opt-freq.out --optimization --format csv -o energy.csv
orcaview results Examples/water-opt-freq.out --frame 5 --format xyz -o final.xyz
orcaview curve Examples/water-opt-freq.out opt.pdf --kind optimization --relative
```

### 生成输入并分析已有文件

前两条命令保存目标为 ORCA 7.0.0 的项目并写出输入。后两条导出展宽红外曲线，并用 Löwdin 方法计算 OH 自由基 β 自旋 HOMO 的组成。在这个示例中，氧约占 97.26%，氢约占 2.74%。

```sh
orcaview project Examples/water.xyz --method B3LYP --basis def2-SVP --job OPT --cores 4 --orca-version 7.0.0 -o water.oview.json
orcaview preview water.oview.json -o water.inp
orcaview spectrum Examples/water-raman.out --table ir --format curve --fwhm 18 -o ir.csv
orcaview wavefunction composition Examples/Orbitals/OH.molden.input --orbital HOMO --spin beta --method lowdin
```

### 准备五点 O–H 键长扫描

扫描从 0.96 Å 到 1.16 Å。命令会新建 `water-scan` 目录，重复运行时请换一个尚未存在的输出目录名。运行 ORCA 前请核对生成的输入。后两条帮助命令可查看其他工作流和波函数分析工具。

```sh
orcaview workflow prepare scan Examples/water.xyz --coordinate bond --atoms 1,2 --start 0.96 --stop 1.16 --steps 5 --method HF --basis STO-3G --cores 1 -o water-scan
orcaview workflow prepare --help
orcaview wavefunction --help
```

## 验证范围

Beta 11 有 101 个末级命令，其中包含 49 个工作流模板，涵盖扫描、NEB-TS、激发态、活性空间、QM/MM 和溶剂化等任务。标准包完成了 48 种工作流的生成和回读检查。从 SMILES 或 SDF 生成构象还需可选的 RDKit 后端。标准包可读取 RDKit JSON，并使用 Open Babel 优化结构。

| 发行前检查 | 覆盖范围 |
| --- | --- |
| 输入生成 | 564 个预设、1,212 个方法与任务组合、29,082 组输入变体。数字仅统计输入生成检查。 |
| ORCA 实算 | ORCA 6.1.1 和 7.0.0 各运行 8 项工作流。方法目录和手册索引以 6.1.1 为基础，7.0.0 验证覆盖选定的工作流。 |
| 桌面发行包 | 在 Windows x64、Apple Silicon 和 Linux x86-64 上完成原生安装包检查。分子工具面向有限体系。 |

## 引用与反馈

**OrcaView by lightzfpwings** 于 [2026 年 11 月 20 日](HISTORY.zh-CN.md#首次发布)首次发布。[GH Archive](HISTORY.zh-CN.md#gh-archive) 独立记录了 12 月 1 日的 Alpha 89。该项目与其他账户下的同名项目相互独立。引用时请注明实际使用的版本，并单独记录 ORCA 版本。

> lightzfpwings and OrcaView contributors (2026). *OrcaView* (version 0.1.0b11) [Computer software]. [GitHub release](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11).

**ChemRxiv 预印本**　介绍 OrcaView 的设计、计算流程或验证结果时，请引用这篇预印本。

> Zhang, F., & Guo, Z. (2026). *OrcaView: Linking ORCA Calculations to Molecular Geometries and Offline Wavefunction Analysis* (Version 1) [Preprint]. ChemRxiv. [10.26434/chemrxiv.15015339/v1](https://doi.org/10.26434/chemrxiv.15015339/v1)

**Beta 11 复现数据**　如果使用了归档中的算例、数值验证基准或发布记录，请另行引用以下数据集。

> Zhang, F., & Guo, Z. (2026). *OrcaView: Reproducibility Archive, Verification Benchmarks, and Release Provenance Records* (0.1.0b11) [Data set]. Zenodo. [https://doi.org/10.5281/zenodo.25721187](https://doi.org/10.5281/zenodo.25721187)

[下载 BibTeX](https://zenodo.org/records/25721187/export/bibtex) · [浏览全部归档版本](https://doi.org/10.5281/zenodo.25721186)

[反馈问题](https://github.com/lightzfpwings/OrcaView/issues)时，请附运行平台、软件版本、所选作业或帧，以及去除隐私信息的最小示例。如有相关的日志行，请一并提供。

OrcaView 自有软件采用 [MIT 许可](LICENSE)。复制软件或其实质部分时，请保留版权和许可声明。第三方组件沿用各自许可，ORCA 由其官方渠道另行提供。

[首页](README.md) · [引用信息](CITATION.cff) · [版本沿革](HISTORY.zh-CN.md) · [Qt、Open Babel 与运行环境许可](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources) · [FFmpeg 与 x264](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-ThirdParty-FFmpeg-0.1.0b11.zip)
