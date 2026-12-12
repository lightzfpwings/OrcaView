# OrcaView downloads

OrcaView prepares molecular calculations and reads results from ORCA. This is the public release repository for the desktop application.

**Beta 9 supports ORCA 6.1.1 and ORCA 7.0.0.** New and older unversioned projects default to 6.1.1. Choose **Target ORCA version** in Calculation settings or pass `--orca-version 7.0.0` on the command line. When running a calculation, select the executable from the matching ORCA installation.

**兼容性**　Beta 9 已用独立安装的 ORCA 6.1.1 和 7.0.0 验证。默认使用 6.1.1，可在计算设置或命令行选择 7.0.0。打开旧项目和读取已有结果时可继续使用原来的工作流程。

**Beta 9 fixes**　The Windows GUI updater now retries cleanup of a locked old launcher in the background. The Calculation menu places **Advanced calculations…** immediately after **Find method…**.

**Windows 升级提示**　从 Beta 8 及更早版本升级时请先关闭其他 OrcaView 实例。本次升级仍由旧版更新器处理。如果提示新版已安装但旧程序被占用，退出全部实例并重新打开新版即可重试清理。请将个人项目和修改过的示例放在安装目录之外。

| Platform | Beta 9 installer |
| --- | --- |
| macOS on Apple Silicon | [Disk image](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b9/OrcaView-0.1.0b9.macOS-arm64.dmg) |
| Windows x64 | [Portable ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b9/OrcaView-0.1.0b9-Windows-x64-portable.zip) |
| Linux x86-64 | [Portable tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b9/OrcaView-0.1.0b9-Linux-x86_64.tar.gz) |

Use **Help → Check for Updates…** to find available updates. The release includes the SHA-256 manifest and optional language and color extensions. Running calculations requires a separate ORCA installation. [Release notes and checksums](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b9)

macOS builds through a55 use the DMG for manual installation. Windows builds through a42 use the portable ZIP for manual installation. Beta 6 installations on the former update feed can install Beta 7 first, then check for updates again to reach Beta 9.

## Bundled dependencies

[Qt, Open Babel, and interpreter sources and notices](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources) · [FFmpeg and x264 sources and notices](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b9/OrcaView-ThirdParty-FFmpeg-0.1.0b9.zip)
