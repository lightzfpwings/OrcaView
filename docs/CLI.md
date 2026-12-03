# OrcaView 命令行与批处理

[English](CLI.en.md) · [中文桌面手册](MANUAL.zh-CN.md) · [CLI 覆盖矩阵](CLI_COVERAGE.md)

本手册适用于 OrcaView 0.1.0a99 和 0.1.0b1。

运行 `orcaview --help` 查看入口，子命令和嵌套命令均支持 `--help`。示例中以 `Examples/` 开头的路径指桌面包附带的文件。请在可写目录运行，路径带空格时加引号。

| 安装方式 | 命令入口 |
| --- | --- |
| Python 安装 | `orcaview --help` 或 `python -m orcaview --help` |
| macOS Apple Silicon | `/Applications/OrcaView.app/Contents/MacOS/OrcaView --help` |
| Linux x86-64 | 在解压目录运行 `./OrcaView --help` |
| Windows x64 | 在 PowerShell 中运行 `& '.\OrcaView.exe' --help \| Out-Host` |

以下示例统一使用 `orcaview`，运行时换成你的入口。Windows 便携程序同时承担图形启动器，交互式 PowerShell 可把输出接入管道以等待进程，例如 `& '.\OrcaView.exe' resources | ConvertFrom-Json`。批处理程序可直接以子进程运行 `OrcaView.exe`，等待退出并读取标准输出与退出码。[PowerShell 进程等待说明](https://learn.microsoft.com/powershell/module/Microsoft.PowerShell.Management/Start-Process)

从源码运行时，`python -m pip install .` 提供核心数据命令。`python -m pip install ".[gui]"` 另外安装离屏 Qt 渲染、NumPy 波函数分析、Open Babel 和视频编码所需的依赖。本机计算需要独立安装 ORCA，当前面向 ORCA 6.1.1。

## 新任务的核数和内存

桌面和命令行新建计算都默认使用 **16 核、每个 ORCA 进程 4096 MB**。生成的输入中对应 `nprocs 16` 和 `%maxcore 4096`。例如，`orcaview preview molecule.xyz --cores 8` 使用 8 核、每进程 4096 MB。也可以单独指定 `--maxcore`。打开已有项目时沿用保存的核数和内存，`--reset-calculation` 可恢复全部计算选项的默认值。

`orcaview resources` 以 JSON 输出当前节点的 CPU 上限和可用内存。`target` 对应新任务的固定默认值，`recommended` 显示按该节点资源算出的建议值。建议按可用内存的 75% 估算，在 Linux 上还会计入 CPU 亲和性、可读取的 cgroup 配额和 Slurm 的本节点分配。[ORCA 内存设置说明](https://www.faccts.de/docs/orca/6.1/manual/contents/quickstartguide/troubleshooting.html#out-of-memory-oom)

## 无桌面的行为

数据、项目、计算、设置和光谱数据导出可在终端运行。无桌面会话、图形后端不可用或显式设定 `ORCAVIEW_HEADLESS=1` 时，`gui` 跳过显示并以状态 0 退出。在 SSH、调度器或持续集成任务中可以显式设置这个环境变量。

`render`、`spectrum --format png` 和 `gui --screenshot` 在独立进程中使用软件离屏渲染，成功时安静退出。桌面包自带 Qt 离屏插件；源码安装可使用项目的 `gui` 依赖。生成图片需要可加载的离屏后端及系统运行库，缺少时命令返回非零并写入标准错误。渲染超时以秒为单位，由 `ORCAVIEW_RENDER_TIMEOUT` 指定，默认为 300。结果数据与设置可在完全没有 Qt 的安装中使用。读取 MOL/SDF、3D 优化等原本依赖 Open Babel 的操作仍需要对应的化学引擎。

## 从命令行查看轨道

运行 `orcaview gui job.uno`，确认转换后即可查看自然占据数和等值面。要直接生成图片，可运行 `orcaview gui job.uno --workspace orbitals --screenshot uno.png`。桌面包中附有 OH 的 UNO、UNSO 两个示例和水分子的 HOMO Cube 文件。[轨道文件及分解方法](ORBITALS.md)

## 常用入口

| 目标 | 命令 |
| --- | --- |
| 导入分子、ORCA 输出或旧项目，保存为项目 | `orcaview project water.xyz -o water.oview.json` |
| 创建空草图或获取桌面内置示例 | `project --new empty`、`project --new carbon`、`project --demo m1`、`project --demo m6`，配合 `-o PROJECT` |
| 保留历史和结果，另存项目或导出当前 XYZ | `project PROJECT -o COPY.oview.json`、`project PROJECT -o geometry.xyz` |
| 按原项目规则迁移 schema 1 | `migrate OLD.oview.json NEW.oview.json` |
| 更新计算设置、基组、电子态和 ORCA 输入块 | `project PROJECT --job OPT --cores 4 --set scf.MaxIter=250 -o opt.oview.json` |
| 生成闭壳层 DLPNO-MP2 优化输入 | `preview water.xyz --method DLPNO-MP2 --job OPT --opt-convergence TightOpt --pno-preset TightPNO` |
| 预览或导出计算输入 | `preview opt.oview.json -o job.inp`，省略 `-o` 则写标准输出 |
| 应用编辑过的输入并规范化 | `preview water.xyz --edit-input edited.inp -o normalized.inp` |
| 将同一份编辑保存为项目 | `project water.xyz --edit-input edited.inp -o edited.oview.json` |
| 读写独立原生 ORCA 输入、通过管道编辑 | `native-input job.inp`、`native-input - -o edited.inp`，保留 UTF-8 BOM 与原始换行 |
| 检索公开 PDB、筛选含 DNA 的条目并下载原始坐标 | `pdb search`、`pdb info`、`pdb download` |
| 结构设计、选区、键长、补氢、二维整理、三维优化、恢复历史和片段传递 | `design INPUT --script steps.json -o edited.oview.json`、`fragment export`、`fragment import`。[设计命令](CLI_DESIGN.md) |
| 计算方法、主机资源和手册 | `methods`、`methods B3LYP --blocks`、`resources`、`manual MaxIter` |
| 运行本地作业、查询执行记录和产物 | `run opt.oview.json --orca /absolute/path/to/orca --workdir attempts`、`attempts attempts --id ID --artifacts` |
| 浏览摘要、复合作业、结果帧、反应路径、原子数据和出处 | `inspect job.out --job OPT`、`results job.out --jobs`、`results job.out --frames`、`results job.out --irc`、`results job.out --neb`。[结果和光谱命令](CLI_RESULTS.md) |
| 导出优化、IRC 或 NEB 曲线 | `curve job.out path.pdf --kind irc` |
| 查看或导出光谱 | `spectrum job.out` 先列出谱表，再用 `--table 1 --format curve -o curve.csv` 或 `--table 1 --format pdf -o plot.pdf` |
| 导出结构、骨架图、轨道图或振动 | `render FILE IMAGE`、`render FILE IMAGE --view ribbon`、`wavefunction render FILE IMAGE`、`vibration FILE MOVIE --mode NUMBER` |
| 转换和分析轨道、布居与实空间场 | `wavefunction convert`、`orbitals`、`composition`、`populations`、`field`、`surface-esp`、`nbo` |
| 在桌面打开指定文件或静默截取工作区 | `gui water.xyz --workspace design`、`gui water.xyz --workspace input --screenshot window.png` |
| 更改元素配色、模型、原子尺寸、键粗细、成键距离 | `settings appearance` 与 `render`，见下文 |
| 语言、语言包目录 | `settings language --directory /path/to/language-packs --locale zh-Hans` |
| 检查更新、下载、安装或替换当前安装 | `update check`、`update download DIR`、`update install DIR`、`update replace-current`。便携版替换当前运行目录时返回后台安装状态及错误日志位置。可以用 `--tag` 直接查找一个更高的官方发布版本。 |

只有显式加上 `--finite` 才会将周期性输入作为有限结构导入。读取项目时沿用保存的计算设置，命令行传入的选项覆盖相应字段。可使用 `--reset-calculation` 从默认值开始，`--clear-blocks` 清除已保存的输入块覆盖项。运行计算按作业建立独立目录，可用 `--timeout` 限时或 Ctrl-C 取消。

`preview`、`project` 和 `run` 可用 `--frame 2` 选择多帧 XYZ 的第二帧，用 `--log-job` 选择复合日志中的具体作业。用 `attempts WORKDIR` 查找作业 ID，在另一个终端运行 `attempts WORKDIR --cancel ID` 可请求取消正在运行的作业。运行需要另行安装适用于本机的 ORCA。Windows 将 `--orca` 指向 `orca.exe` 的绝对路径。多核作业还需要按 ORCA 要求配置本机并行运行环境。

`native-input job.out --from-log --log-job 2 -o recovered.inp` 可导出单个作业的回显输入。`run recovered.inp --native --orca /absolute/path/to/orca --workdir attempts` 按原生单作业输入运行。`--companion FILE` 可用多次，例如指定被本作业读取的 XYZ 或 GBW。暂存时按文件名复制到作业目录。`--cores` 和 `--maxcore` 可限制允许通过的静态设置。动态 Compound、多作业原生脚本和外部包含需要交给 ORCA 直接执行。

拖拽、点选、动画播放和对话框属于窗口交互。批处理中用帧号、原子编号、相机参数、结构编辑命令及导出文件获得对应结果。用 `gui` 从终端打开交互视图。

`--edit-input` 接受一个含内嵌 `* xyz` 坐标段的单任务输入，传 `-` 可从标准输入读取。桌面预览和 `preview`、`project`、`run` 使用相同的解析器。程序先应用文本，再应用单独传入的参数，例如 `--cores 8`。未声明的核数和内存采用新任务默认值。格式化会统一空格、块缩进和坐标小数位，自定义注释集中在文件开头。无法映射到参数面板的指令会报告错误，独立原生输入编辑器可保存这类文本。

例如，`orcaview preview water.xyz --job OPT_FREQ --method B3LYP-D4 --solvation SMD --solvent water` 生成 `Opt Freq`。RI-MP2 气相任务的优化加频率生成 `Opt NumFreq`。两者与桌面预览共用频率规则。[ORCA 6.1.1 振动频率](https://orca-manual.mpi-muelheim.mpg.de/contents/structurereactivity/frequencies.html)

`orcaview preview ts-guess.xyz --job OPT_TS_FREQ --method r2SCAN-3c --set geom.Calc_Hess=true` 生成 `OptTS Freq`，在过渡态优化后计算频率。桌面输入栏可选择 **过渡态优化 + 频率**，也可在预览中编辑为 `OptTS NumFreq`。[ORCA 过渡态优化教程](https://www.faccts.de/docs/orca/6.1/tutorials/react/tsopt.html)

## 批量设计与结构片段

```sh
orcaview design Examples/water.xyz --apply '{"op":"set-bond-length","atom_ids":[1,2],"target":1.02}' -o edited.oview.json
orcaview fragment export edited.oview.json water.fragment.json --atoms 1
orcaview fragment import water.fragment.json dimer.oview.json --into edited.oview.json
orcaview design --apply '{"op":"generate-biopolymer","polymer":"dna","value":"ACGT"}' -o duplex.oview.json
```

`--apply` 可重复。较长的操作序列可将 JSON 数组存为文件供 `--script FILE` 读取，或用 `--script -` 从标准输入读取。`design` 输出当前结构和各步的 JSON 报告，指定 `-o` 才写入项目。原子行号从 1 开始，可用项目内的稳定原子 ID 代替行号。距离和坐标用 Å，角度用度。蛋白质或 DNA 可用标准序列离线生成。输入 PDB ID 时需要网络。[完整 JSON 参数表](CLI_DESIGN.md#operations)

| 工作 | 设计操作 |
| --- | --- |
| 选区、测量、对称性和结构检查 | `select`、`measure`、`symmetry`、`diagnostics` |
| 添加、替换、删改或移动原子 | `add-atoms`、`attach-atom`、`replace-element`、`delete-atoms`、`reorder-atoms`、`move-atom` |
| 调整键、键长或距离 | `set-bond`、`set-bond-length`、`set-distance` |
| 设计分子片段、环或骨架 | `insert-fragment`、`translate-fragment`、`rotate-fragment`、`insert-ring`、`generate-biopolymer` |
| 处理二维草图和三维优化 | `move-sketch-atom`、`set-sketch-layout`、`clean-2d`、`optimize-3d`、`optimize-hbonds` |
| 补氢、设置电子态或切换修订 | `add-hydrogen`、`add-hydrogens`、`set-electronic-state`、`use-geometry`、`undo`、`redo` |

## 打开 RDKit 和下载公开结构

```sh
orcaview project molecule.rdkit --rdkit-record 2 --no-optimize-3d -o original.oview.json
orcaview project molecule.rdkit --rdkit-record 2 --optimize-3d -o optimized.oview.json
orcaview pdb search "DNA dodecamer" --dna --limit 6
orcaview pdb info 1BNA
orcaview pdb download 1BNA --dna --format mmcif -o 1bna.mmcif
```

RDKit 导入使用 JSON 或 CommonChem 交换文件。带格式文件头的普通 `.json` 会按内容识别。批处理默认读取第一个分子和文件内已有构象。`--rdkit-record` 从 1 开始，可选用 `--optimize-3d` 对符合条件的结构进行 Open Babel 优化，并在项目里记录力场。这两个选项也适用于 `preview`、`run`、`design`、`render` 和 `gui`。[RDKit JSON 格式](https://www.rdkit.org/docs/RDKit_Book.html#json-support)

`pdb search --dna` 可直接浏览含 DNA 的条目。`pdb download` 保存原始坐标文件，并在 JSON 中报告文件路径、编号、下载 URL 和 SHA-256。下载时加 `--dna` 可要求条目含有已存档的 DNA。需要覆盖同名文件时加 `--replace`。[RCSB 结构文件服务](https://www.rcsb.org/docs/programmatic-access/file-download-services)

Windows 上用 `settings file-associations` 查询登记状态，`--register` 注册候选应用，`--open-settings` 打开系统设置供最后确认。

## 查询结果与导出数据

```sh
orcaview results Examples/water-opt-freq.out --frames
orcaview results Examples/water-opt-freq.out --frame 1 --format xyz -o frame.xyz
orcaview results Examples/water-opt-freq.out --optimization --format csv -o energy.csv
orcaview curve Examples/water-opt-freq.out opt.pdf --kind optimization --relative
orcaview vibration Examples/water-opt-freq.out bend.gif --mode 6 --rotate y:30
orcaview spectrum Examples/water-raman.out --table ir --format curve --fwhm 18 -o ir.csv
orcaview render Examples/hydroxyl-populations.out spin.png --population mulliken-spin --population-mode both --population-symmetric
```

`results` 默认列出可用内容。用 `--jobs`、`--frames` 和 `--log-job` 选复合日志和坐标帧，或用 `--geometry`、`--dataset` 按编号、持久 ID 或对应类型查找。`--properties` 或 `--property` 读取打印标量，`--irc`、`--neb` 和 `--normal-modes` 读取路径或振动组，`--evidence` 和 `--all` 输出来源或完整结果。JSON 保留单位、ID 和来源，按选择器支持 CSV、TSV 或 XYZ。将 IRC、NEB 和优化的配套轨迹文件放在日志旁可补充坐标。

`curve` 支持以 `--run` 选路径、以 `--point` 标记数据点。`vibration` 的 `--mode` 是 ORCA 打印的模式编号，默认选最后一组有匹配坐标和位移向量的数据。用 `--group N` 可指定较早的一组。光谱的 `--table` 接受编号或唯一谱种，`--format` 接受 `table`、`sticks`、`curve`、`png`、`jpg`、`jpeg`、`bmp`、`pdf`。可设置线宽、宽化、区间、坐标方向、图层和画布。NMR 屏蔽谱用 `--element` 筛元素，并可通过 `--reference-ppm` 换算化学位移。[结果导出参数](CLI_RESULTS.md) · [日志字段覆盖](ORCA_LOG_COVERAGE.md)

## 外观与静默出图

```sh
orcaview settings appearance --model ball-and-stick --atom-scale 1.2 --bond-scale 0.8 --bond-distance-factor 1.25
orcaview settings appearance --import-palette color-packs/contrast.json
orcaview render water.xyz water.png --model space-filling --rotate y:30 --width 800 --height 600 --scale 2
orcaview render water.oview.json sketch.pdf --view 2d --color-pack color-packs/contrast.json
orcaview render protein.pdb ribbon.png --view ribbon --view-along x --rotate y:32
orcaview render duplex.pdb cartoon.png --view cartoon --rotate z:25
orcaview settings appearance --reset
```

`settings` 的改动在下一次命令及桌面启动时生效。单次 `render` 传入的选项只作用于这次导出。结构图支持 PNG、JPEG、BMP、PDF，可控制尺寸、留白或裁切、分辨率、透明背景、相机和标签。用 `ORCAVIEW_CONFIG_DIR` 可以为一批任务指定独立的偏好与配色目录。

以 `--view-along x|y|z` 沿指定正轴观察，按顺序应用多次 `--rotate`，再用 `--zoom` 和 `--pan` 构图。`gui --workspace design --screenshot FILE` 还可用 `--polymer-style`、`--left-zoom` 和 `--left-pan` 控制左侧蛋白质或 DNA 视图。该视图跟随右侧旋转，并独立缩放、平移。

## 在 Linux 或 macOS 批量导出

```sh
set -e
export ORCAVIEW_HEADLESS=1
mkdir -p images
for input in ./*.xyz; do
    [ -f "$input" ] || continue
    name=${input##*/}
    orcaview render "$input" "images/${name%.xyz}.png" --model wireframe
done
```

数据命令向标准输出写 UTF-8 文本、JSON 或 CSV。批处理可根据退出状态判断本次命令是否完成；图片导出失败不会以成功状态返回。

## 在 Windows 批量出图

```powershell
$orcaView = 'C:\Apps\OrcaView\OrcaView.exe'
New-Item -ItemType Directory -Force images | Out-Null
Get-ChildItem -File -Filter '*.xyz' | ForEach-Object {
    & $orcaView render $_.FullName (Join-Path images ($_.BaseName + '.png')) --model wireframe | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "OrcaView failed for $($_.Name)" }
}
```

## 退出码、更新与排查

退出码 0 表示成功，2 表示命令或输入被拒绝。`run` 另以 1 表示作业失败，以 130 表示取消。用 `attempts DIR --id ID --artifacts` 查看留存的详细状态和输出。出图失败时先检查 Qt 离屏运行库，确需延长时再改 `ORCAVIEW_RENDER_TIMEOUT`。当结果缺少坐标时，先查询帧清单和来源，再检查配套轨迹是否位于日志旁。

扩展包先解压，再用 `settings language --directory … --locale …` 或 `settings appearance --import-palette …` 安装对应的内容。`update check`、`update download DIR`、`update install DIR`、`update replace-current` 依次覆盖检查、下载、另处安装与原位更新，用 `--tag` 查询一个符合当前更新渠道的新版本，安装命令支持 `--archive` 复用经过校验的本地包。更新需要联网读取官方发布信息。[扩展安装](extensions/README.md)

## 波函数分析

`wavefunction` 读取 Molden、支持的 ORCA 轨道二进制文件以及关联原始波函数的 OrcaView 项目。命令行需要 NumPy。桌面包已内置计算内核。

```sh
orcaview wavefunction convert job.gbw -o job.molden.input
orcaview wavefunction field elf examples/orbitals/formaldehyde.molden.input --spacing 0.20 --padding 2 -o elf.cube
orcaview wavefunction field lol examples/orbitals/formaldehyde.molden.input -o lol.cube
orcaview wavefunction field spin-density examples/orbitals/OH.molden.input -o oh-spin.cube
orcaview wavefunction populations examples/orbitals/OH.molden.input --method lowdin --format csv -o hydroxyl.csv
orcaview wavefunction nbo examples/orbitals/formaldehyde.molden.input --threshold 0.95 -o formaldehyde-nbo.json
orcaview wavefunction orbitals examples/orbitals/OH.molden.input --orbital-set natural
orcaview wavefunction composition examples/orbitals/OH.molden.input --spin beta --orbital HOMO --method lowdin
orcaview wavefunction render examples/orbitals/OH.molden.input orbital.png --spin beta --orbital HOMO
```

`wavefunction convert` 将受支持的 ORCA 二进制轨道文件转换为经过校验的 Molden 文件。省略 `-o` 会写入同源配套文件。用 `--converter /path/to/orca_2mkl` 可指定 ORCA 自带转换器。仅在明确使用 `--replace` 时才覆盖现有的常规 Molden 文件。

`field` 也接受 `density`，网格间距与外延以 Å 计。原子布居方法还包括 `mulliken` 和 `npa`。原子编号从 1 开始，自旋布居为 α 与 β 电子数之差。NBO 的阈值表示该自旋通道满占据的比例。完整正则轨道能量可用于估算供受体 E(2)。[计算方法、输入要求与甲醛数值对照](ORBITALS.md#wavefunction-analysis)


### 表面静电势与电荷密度

```sh
orcaview wavefunction surface-esp examples/orbitals/formaldehyde.molden.input --isovalue 0.001 --color-limit 0.05 -o formaldehyde-esp.ply
orcaview wavefunction field esp examples/orbitals/formaldehyde.molden.input -o potential.cube
orcaview wavefunction field charge-density examples/orbitals/formaldehyde.molden.input -o electronic-charge.cube
orcaview wavefunction field density-laplacian examples/orbitals/OH.molden.input -o laplacian.cube
```

`surface-esp` 用电子密度等值面确定形状，并在每个顶点计算静电势。PLY 保存实际电势和显示用的 RGB 值。默认负值为红、零为白、正值为蓝，色标范围为 ±0.05 Eh/e。`field` 还支持 `density-gradient`、`alpha-density` 和 `beta-density`。电子密度为正的电子数密度，电子电荷密度为 −eρ。原子核作为点电荷计入静电势。[计算方法与数值对照](ORBITALS.md#electrostatic-potential-and-charge-density)
