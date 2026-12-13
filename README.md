# OrcaView downloads

OrcaView prepares molecular calculations and reads results from ORCA. This is the public release repository for the desktop application.

**Beta 10 supports ORCA 6.1.1 and ORCA 7.0.0.** New and older unversioned projects default to 6.1.1. Choose **Target ORCA version** in Calculation settings or pass `--orca-version 7.0.0` on the command line. When running a calculation, select the executable from the matching ORCA installation.

**兼容性**　Beta 10 已用独立安装的 ORCA 6.1.1 和 7.0.0 验证。默认使用 6.1.1，可在计算设置或命令行选择 7.0.0。打开旧项目和读取已有结果时可继续使用原来的工作流程。

**Beta 10 fixes**　This release restores file drops, protects original structures during export and improves ORCA input validation, orbital analysis and updates on Windows. The macOS app is ad hoc signed and has not been notarized by Apple.

**本次更新**　恢复文件拖放，防止导出结果时覆盖原结构，改进 ORCA 输入校验、轨道分析与 Windows 更新。macOS 采用本地临时签名，未经 Apple 公证。

**Windows 升级提示**　从 Beta 8 及更早版本升级时请先关闭其他 OrcaView 实例。本次升级仍由旧版更新器处理。如果提示新版已安装但旧程序被占用，退出全部实例并重新打开新版即可重试清理。请将个人项目和修改过的示例放在安装目录之外。

| Platform | Beta 10 installer |
| --- | --- |
| macOS on Apple Silicon | [Disk image](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/OrcaView-0.1.0b10.macOS-arm64.dmg) |
| Windows x64 | [Portable ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/OrcaView-0.1.0b10-Windows-x64-portable.zip) |
| Linux x86-64 | [Portable tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/OrcaView-0.1.0b10-Linux-x86_64.tar.gz) |

Use **Help → Check for Updates…** to find available updates. The release includes the SHA-256 manifest and optional language and color extensions. Running calculations requires a separate ORCA installation. [Release notes and checksums](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b10)

macOS builds through a55 use the DMG for manual installation. Windows builds through a42 use the portable ZIP for manual installation. Beta 6 installations on the former update feed can install Beta 7 first, then check for updates again to reach Beta 10.

[Language pack](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/OrcaView-Extensions-01-Language-0.1.0b10.zip) · [Color pack](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/OrcaView-Extensions-02-Color-0.1.0b10.zip) · [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/SHA256UMS.txt)

## Bundled dependencies

[Qt, Open Babel, and interpreter sources and notices](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources) · [FFmpeg and x264 sources and notices](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/OrcaView-ThirdParty-FFmpeg-0.1.0b10.zip)
