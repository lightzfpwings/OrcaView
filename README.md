# OrcaView downloads

OrcaView prepares molecular calculations and reads results from ORCA. This is the public release repository for the desktop application.

**Beta 11 supports ORCA 6.1.1 and ORCA 7.0.0.** New and older unversioned projects default to 6.1.1. Choose **Target ORCA version** in Calculation settings or pass `--orca-version 7.0.0` on the command line. When running a calculation, select the executable from the matching ORCA installation.

**兼容性**　Beta 11 已用独立安装的 ORCA 6.1.1 和 7.0.0 验证。默认使用 6.1.1，可在计算设置或命令行选择 7.0.0。打开旧项目和读取已有结果时可继续使用原来的工作流程。

**Opening files on Windows**　Right-click a supported file, choose **Open with → Choose another app**, browse to the extracted `OrcaView.exe` and choose **Always**. Windows remembers the choice for that extension. Beta 11 also protects source files when exporting from multi-file projects and checks the installation path again before replacing a portable copy. The macOS app is ad hoc signed and has not been notarized by Apple.

**Windows 双击打开**　右键单击支持的文件，选择 **打开方式 → 选择其他应用**，找到解压后的 `OrcaView.exe`，选择 **始终**。每种扩展名可单独设置。Beta 11 还加强了多源文件项目的导出保护，并在替换便携版前再次核对安装位置。macOS 应用采用本地临时签名，未经 Apple 公证。

**Windows 升级提示**　从 Beta 8 及更早版本升级时请先关闭其他 OrcaView 实例。本次升级仍由旧版更新器处理。如果提示新版已安装但旧程序被占用，退出全部实例并重新打开新版即可重试清理。请将个人项目和修改过的示例放在安装目录之外。

| Platform | Beta 11 installer |
| --- | --- |
| macOS on Apple Silicon | [Disk image](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11.macOS-arm64.dmg) |
| Windows x64 | [Portable ZIP](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Windows-x64-portable.zip) |
| Linux x86-64 | [Portable tar.gz](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-0.1.0b11-Linux-x86_64.tar.gz) |

Use **Help → Check for Updates…** to find available updates. The release includes the SHA-256 manifest and optional language and color extensions. Running calculations requires a separate ORCA installation. [Release notes and checksums](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11)

macOS builds through a55 use the DMG for manual installation. Windows builds through a42 use the portable ZIP for manual installation. Beta 6 installations on the former update feed can install Beta 7 first, then check for updates again to reach Beta 11.

[Language pack](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-01-Language-0.1.0b11.zip) · [Color pack](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-Extensions-02-Color-0.1.0b11.zip) · [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt)

## Bundled dependencies

[Qt, Open Babel, and interpreter sources and notices](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources) · [FFmpeg and x264 sources and notices](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/OrcaView-ThirdParty-FFmpeg-0.1.0b11.zip)
