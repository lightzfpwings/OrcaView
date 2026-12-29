# OrcaView 版本沿革

[English](HISTORY.md) · **简体中文**　|　[首页](README.md) · [使用指南](README.zh-CN.md) · [Beta](#beta) · [Alpha](#alpha) · [时间对照表](records/release-times.csv)

<a name="first-release"></a>

## 首次发布

**OrcaView 于 2026 年 11 月 20 日 17:50:03（UTC+8）首次发布，首版为 [Alpha 24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24)。** 项目保留的 GitHub 原始发行编号为 `452511092`，`published_at` 为 `2026-11-20T09:50:03Z`。当天的发布检查还记录了对 Windows ZIP 文件头的匿名读取。

## GH Archive

[GH Archive](https://www.gharchive.org/) 独立记录了后续版本 [Alpha 89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89) 的公开发布事件，时间为 **2026 年 12 月 1 日 00:04:18（UTC+8）**。上方 11 月 20 日的首发日期来自 Alpha 24 原始记录。

<details>
<summary>核对 Alpha 89 公开事件和 7 个发行附件</summary>

1. 下载[按小时保存的归档](https://data.gharchive.org/2026-11-30-16.json.gz)。文件名采用 UTC。解压后搜索事件编号 `21751198433`，与仓库保存的[事件原文](records/21751198433.json)比对。
2. 对照 [GitHub 事件字段](https://docs.github.com/en/rest/using-the-rest-api/github-event-types#releaseevent)，确认仓库为 `lightzfpwings/OrcaView`，事件类型为 `ReleaseEvent`，`public` 为 `true`，`payload.action` 为 `published`。
3. 原始发行编号为 `463607641`，标签为 `v0.1.0a89`，事件时间为 `2026-11-30T16:04:18Z`。将 `payload.release.assets` 中的文件按名称与[恢复后的发行记录](https://api.github.com/repos/lightzfpwings/OrcaView/releases/500385430)逐一比对，7 个附件的字节数和 SHA-256 均一致。

</details>

## 历史下载

点击版本号查看安装包和更新说明。下表采用各版本最早的 GitHub 发行记录时间，时区为 UTC+8。GitHub 页面显示的是当前仓库的上架时间。36 个 Alpha 版和 Beta 1 至 4 于 2026 年 12 月 28 日恢复下载，Beta 5 和 Beta 6 此前也有更早的发行记录。[时间对照表](records/release-times.csv)列出了原始和现有的发行编号及时间。仅列出实际发布的版本，因此 Alpha 编号有间隔。

## Beta

| 版本 | 原始发行时间（UTC+8） | 主要变化 | 校验 |
| --- | --- | --- | --- |
| [0.1.0b11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) | 2026-12-25 13:24:11 | Windows 文件打开与导出时的原件保护 · [复现数据](https://doi.org/10.5281/zenodo.25721187) | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt) |
| [0.1.0b10](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b10) | 2026-12-13 13:04:33 | ORCA 输入、结构导出与轨道分析 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/SHA256UMS.txt) |
| [0.1.0b9](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b9) | 2026-12-12 10:55:02 | Windows 升级与计算菜单 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b9/SHA256UMS.txt) |
| [0.1.0b8](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b8) | 2026-12-11 19:15:23 | 选择 ORCA 6.1.1 或 7.0.0 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b8/SHA256UMS.txt) |
| [0.1.0b7](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b7) | 2026-12-08 14:58:03 | 桌面与命令行更新检查 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b7/SHA256UMS.txt) |
| [0.1.0b6](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b6) | 2026-12-07 23:45:07 | 公开安装包与旧更新渠道 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b6/SHA256UMS.txt) |
| [0.1.0b5](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b5) | 2026-12-07 21:10:57 | ORCA 6.1.1 工作流与多尺度建模 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b5/SHA256UMS.txt) |
| [0.1.0b4](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b4) | 2026-12-05 13:06:49 | 大型 ORCA 日志与读取进度 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b4/SHA256UMS.txt) |
| [0.1.0b3](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b3) | 2026-12-04 01:45:36 | 结果表格与性质详情 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b3/SHA256UMS.txt) |
| [0.1.0b2](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b2) | 2026-12-04 00:08:06 | 大型蛋白质与 DNA 结构交互 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b2/SHA256UMS.txt) |
| [0.1.0b1](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b1) | 2026-12-03 21:01:57 | 视角与旋转控件 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/SHA256UMS.txt) |

[返回首发记录](#首次发布) · [下载当前版本](README.md#download-and-install--下载与安装)

## Alpha

| 版本 | 原始发行时间（UTC+8） | 主要变化 | 校验 |
| --- | --- | --- | --- |
| [0.1.0a99](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a99) | 2026-12-03 18:11:16 | Windows 文件关联与结构导入 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a99/SHA256UMS.txt) |
| [0.1.0a98](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a98) | 2026-12-03 15:31:14 | 命令行启动与画布绘制提速 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a98/SHA256UMS.txt) |
| [0.1.0a97](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a97) | 2026-12-03 13:41:15 | 运行结构化与原生 ORCA 输入 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a97/SHA256UMS.txt) |
| [0.1.0a96](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a96) | 2026-12-03 01:48:16 | 蛋白质与 DNA 骨架显示 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a96/SHA256UMS.txt) |
| [0.1.0a95](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a95) | 2026-12-02 14:35:56 | 数值控件与振动显示 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a95/SHA256UMS.txt) |
| [0.1.0a94](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a94) | 2026-12-02 14:13:38 | 频率分组与初始视角 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a94/SHA256UMS.txt) |
| [0.1.0a93](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a93) | 2026-12-02 11:38:49 | 在结果页打开 XYZ 与 ORCA 输出 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a93/SHA256UMS.txt) |
| [0.1.0a92](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a92) | 2026-12-02 01:47:57 | Windows 更新清理 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a92/SHA256UMS.txt) |
| [0.1.0a91](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a91) | 2026-12-01 22:45:48 | 从选中帧继续计算 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a91/SHA256UMS.txt) |
| [0.1.0a90](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a90) | 2026-12-01 20:57:57 | IRC 与 NEB-TS 轨迹 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a90/SHA256UMS.txt) |
| [0.1.0a89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89) | 2026-12-01 00:04:18 | XYZ 轨迹与优化步 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a89/SHA256UMS.txt) |
| [0.1.0a88](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a88) | 2026-11-30 21:30:04 | 旋转与缩放时的 GPU 加速 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a88/SHA256UMS.txt) |
| [0.1.0a87](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a87) | 2026-11-29 22:58:01 | 应用图标与溶剂名称 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a87/SHA256UMS.txt) |
| [0.1.0a85](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a85) | 2026-11-29 11:41:44 | 静电势表面与波函数分析 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a85/SHA256UMS.txt) |
| [0.1.0a80](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a80) | 2026-11-28 02:19:01 | Windows 图标与任务栏 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a80/SHA256UMS.txt) |
| [0.1.0a79](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a79) | 2026-11-28 00:13:22 | 轨道绘制与分析提速 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a79/SHA256UMS.txt) |
| [0.1.0a78](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a78) | 2026-11-27 21:40:31 | 轨道表面与三维遮挡 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a78/SHA256UMS.txt) |
| [0.1.0a76](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a76) | 2026-11-27 19:26:36 | 自然轨道与轨道分解 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a76/SHA256UMS.txt) |
| [0.1.0a75](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a75) | 2026-11-27 16:22:39 | 离线 GBW 转换与轨道平滑 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a75/SHA256UMS.txt) |
| [0.1.0a73](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a73) | 2026-11-27 11:49:12 | 分子轨道 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a73/SHA256UMS.txt) |
| [0.1.0a70](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a70) | 2026-11-27 01:06:44 | 蛋白质与 DNA 设计 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a70/SHA256UMS.txt) |
| [0.1.0a66](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a66) | 2026-11-26 23:47:14 | 原子电荷标注 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a66/SHA256UMS.txt) |
| [0.1.0a65](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a65) | 2026-11-26 23:12:17 | 优化曲线与振动模式 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a65/SHA256UMS.txt) |
| [0.1.0a63](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a63) | 2026-11-26 16:44:07 | 分子片段与氢键 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a63/SHA256UMS.txt) |
| [0.1.0a61](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a61) | 2026-11-26 15:38:21 | 原子布居与核磁共振 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a61/SHA256UMS.txt) |
| [0.1.0a58](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a58) | 2026-11-26 10:46:26 | 计算侧栏修复 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a58/SHA256UMS.txt) |
| [0.1.0a57](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a57) | 2026-11-25 21:07:12 | 光谱图片导出 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a57/SHA256UMS.txt) |
| [0.1.0a56](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a56) | 2026-11-25 19:28:07 | 可编辑的 ORCA 输入预览 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a56/SHA256UMS.txt) |
| [0.1.0a54](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a54) | 2026-11-25 14:27:17 | 原子与化学键编辑 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a54/SHA256SUMS.txt) |
| [0.1.0a53](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a53) | 2026-11-25 11:02:30 | 元素配色与界面语言 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a53/SHA256SUMS.txt) |
| [0.1.0a46](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a46) | 2026-11-24 11:32:35 | 结构图与光谱展宽 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a46/SHA256SUMS.txt) |
| [0.1.0a43](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a43) | 2026-11-23 22:38:28 | Windows 单文件程序 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a43/SHA256SUMS.txt) |
| [0.1.0a42](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a42) | 2026-11-23 21:39:49 | 独立的二维草图与三维几何 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a42/SHA256SUMS.txt) |
| [0.1.0a40](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a40) | 2026-11-22 01:33:24 | Windows 中文显示 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a40/SHA256SUMS.txt) |
| [0.1.0a37](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a37) | 2026-11-21 16:42:00 | 二维与三维分子设计 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a37/SHA256SUMS.txt) |
| [0.1.0a24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24) | 2026-11-20 17:50:03 | 首版发布，支持结构、输入与结果查看 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a24/SHA256SUMS.txt) |

[返回 Beta](#beta) · [使用指南](README.zh-CN.md) · [MIT 许可](LICENSE) · [第三方声明](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources)
