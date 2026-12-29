# OrcaView release history

**English** · [简体中文](HISTORY.zh-CN.md)　|　[Home](README.md) · [User guide](README.en.md) · [Beta](#beta) · [Alpha](#alpha) · [Download CSV](records/release-times.csv)

## First release

**OrcaView first shipped as [Alpha 24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24) on 20 November 2026 at 17:50:03 (UTC+8).** The original GitHub release record has ID `452511092` and `published_at` value `2026-11-20T09:50:03Z`. A same-day check recorded an unauthenticated read of the Windows ZIP header.

## GH Archive

[GH Archive](https://www.gharchive.org/) independently captured a later public release, [Alpha 89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89), at **00:04:18 on 1 December 2026 (UTC+8)**. The November date above comes from the Alpha 24 record.

<details>
<summary>Verify the Alpha 89 event and its seven assets</summary>

1. Download the [hourly archive](https://data.gharchive.org/2026-11-30-16.json.gz). The filename uses UTC. Decompress the file and search for event `21751198433`. Compare it with the [preserved event](records/21751198433.json).
2. Check the [GitHub event fields](https://docs.github.com/en/rest/using-the-rest-api/github-event-types#releaseevent). The repository is `lightzfpwings/OrcaView`, the type is `ReleaseEvent`, `public` is `true` and `payload.action` is `published`.
3. The original release ID is `463607641`, the tag is `v0.1.0a89` and the event time is `2026-11-30T16:04:18Z`. Match each file in `payload.release.assets` by name against the [restored release metadata](https://api.github.com/repos/lightzfpwings/OrcaView/releases/500385430). All seven sizes and SHA-256 digests agree.

</details>

<a name="restored-downloads--历史下载"></a>

## Restored downloads

Select a version for its installers and release notes. The dates below are the earliest recorded GitHub release times in UTC+8. GitHub shows when each page was published in this repository. We restored 36 Alpha releases and Betas 1–4 on 28 December 2026. Betas 5 and 6 also had earlier release pages. The [timestamp table](records/release-times.csv) pairs the original and current IDs and dates. Gaps in Alpha numbering reflect the releases actually distributed.

## Beta

| Version | Original release (UTC+8) | Highlights | Files |
| --- | --- | --- | --- |
| [0.1.0b11](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b11) | 2026-12-25 13:24:11 | Opening files on Windows and protecting project files during export · [Reproducibility data](https://doi.org/10.5281/zenodo.25721187) | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b11/SHA256UMS.txt) |
| [0.1.0b10](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b10) | 2026-12-13 13:04:33 | ORCA input, structure export and orbital analysis | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b10/SHA256UMS.txt) |
| [0.1.0b9](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b9) | 2026-12-12 10:55:02 | Windows updates and the Calculation menu | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b9/SHA256UMS.txt) |
| [0.1.0b8](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b8) | 2026-12-11 19:15:23 | Choosing between ORCA 6.1.1 and 7.0.0 | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b8/SHA256UMS.txt) |
| [0.1.0b7](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b7) | 2026-12-08 14:58:03 | Desktop and command-line update checks | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b7/SHA256UMS.txt) |
| [0.1.0b6](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b6) | 2026-12-07 23:45:07 | Public installers and the former update channel | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b6/SHA256UMS.txt) |
| [0.1.0b5](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b5) | 2026-12-07 21:10:57 | ORCA 6.1.1 workflows and multiscale modeling | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b5/SHA256UMS.txt) |
| [0.1.0b4](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b4) | 2026-12-05 13:06:49 | Opening large ORCA logs | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b4/SHA256UMS.txt) |
| [0.1.0b3](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b3) | 2026-12-04 01:45:36 | Result columns and property details | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b3/SHA256UMS.txt) |
| [0.1.0b2](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b2) | 2026-12-04 00:08:06 | Interaction with large proteins and DNA | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b2/SHA256UMS.txt) |
| [0.1.0b1](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0b1) | 2026-12-03 21:01:57 | View controls and rotation | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0b1/SHA256UMS.txt) |

[Back to the first release](#first-release) · [Current downloads](README.md#download-and-install--下载与安装)

## Alpha

| Version | Original release (UTC+8) | Highlights | Files |
| --- | --- | --- | --- |
| [0.1.0a99](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a99) | 2026-12-03 18:11:16 | Windows file associations and structure imports | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a99/SHA256UMS.txt) |
| [0.1.0a98](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a98) | 2026-12-03 15:31:14 | Faster CLI startup and canvas rendering | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a98/SHA256UMS.txt) |
| [0.1.0a97](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a97) | 2026-12-03 13:41:15 | Running structured and native ORCA inputs | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a97/SHA256UMS.txt) |
| [0.1.0a96](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a96) | 2026-12-03 01:48:16 | Protein and DNA backbone views | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a96/SHA256UMS.txt) |
| [0.1.0a95](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a95) | 2026-12-02 14:35:56 | Numeric controls and vibration display | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a95/SHA256UMS.txt) |
| [0.1.0a94](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a94) | 2026-12-02 14:13:38 | Frequency groups and initial orientation | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a94/SHA256UMS.txt) |
| [0.1.0a93](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a93) | 2026-12-02 11:38:49 | Opening XYZ and ORCA outputs in Result | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a93/SHA256UMS.txt) |
| [0.1.0a92](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a92) | 2026-12-02 01:47:57 | Windows update cleanup | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a92/SHA256UMS.txt) |
| [0.1.0a91](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a91) | 2026-12-01 22:45:48 | New tasks from selected frames | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a91/SHA256UMS.txt) |
| [0.1.0a90](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a90) | 2026-12-01 20:57:57 | IRC and NEB-TS trajectories | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a90/SHA256UMS.txt) |
| [0.1.0a89](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a89) | 2026-12-01 00:04:18 | XYZ trajectories and optimization steps | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a89/SHA256UMS.txt) |
| [0.1.0a88](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a88) | 2026-11-30 21:30:04 | GPU acceleration during rotation and zoom | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a88/SHA256UMS.txt) |
| [0.1.0a87](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a87) | 2026-11-29 22:58:01 | Application icon and solvent names | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a87/SHA256UMS.txt) |
| [0.1.0a85](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a85) | 2026-11-29 11:41:44 | Electrostatic surfaces and wavefunction analysis | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a85/SHA256UMS.txt) |
| [0.1.0a80](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a80) | 2026-11-28 02:19:01 | Windows icons and taskbar | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a80/SHA256UMS.txt) |
| [0.1.0a79](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a79) | 2026-11-28 00:13:22 | Faster orbital surfaces and analysis | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a79/SHA256UMS.txt) |
| [0.1.0a78](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a78) | 2026-11-27 21:40:31 | Orbital surfaces and depth ordering | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a78/SHA256UMS.txt) |
| [0.1.0a76](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a76) | 2026-11-27 19:26:36 | Natural orbitals and decomposition | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a76/SHA256UMS.txt) |
| [0.1.0a75](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a75) | 2026-11-27 16:22:39 | Offline GBW conversion and smoother orbitals | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a75/SHA256UMS.txt) |
| [0.1.0a73](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a73) | 2026-11-27 11:49:12 | Molecular orbitals | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a73/SHA256UMS.txt) |
| [0.1.0a70](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a70) | 2026-11-27 01:06:44 | Protein and DNA design | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a70/SHA256UMS.txt) |
| [0.1.0a66](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a66) | 2026-11-26 23:47:14 | Atomic charge labels | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a66/SHA256UMS.txt) |
| [0.1.0a65](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a65) | 2026-11-26 23:12:17 | Optimization curves and vibrational modes | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a65/SHA256UMS.txt) |
| [0.1.0a63](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a63) | 2026-11-26 16:44:07 | Molecular fragments and hydrogen bonds | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a63/SHA256UMS.txt) |
| [0.1.0a61](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a61) | 2026-11-26 15:38:21 | Atomic populations and NMR | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a61/SHA256UMS.txt) |
| [0.1.0a58](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a58) | 2026-11-26 10:46:26 | Calculation sidebar fixes | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a58/SHA256UMS.txt) |
| [0.1.0a57](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a57) | 2026-11-25 21:07:12 | Spectrum image export | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a57/SHA256UMS.txt) |
| [0.1.0a56](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a56) | 2026-11-25 19:28:07 | Editable ORCA input preview | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a56/SHA256UMS.txt) |
| [0.1.0a54](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a54) | 2026-11-25 14:27:17 | Atom and bond editing | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a54/SHA256SUMS.txt) |
| [0.1.0a53](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a53) | 2026-11-25 11:02:30 | Element colors and interface languages | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a53/SHA256SUMS.txt) |
| [0.1.0a46](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a46) | 2026-11-24 11:32:35 | Structure figures and spectral broadening | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a46/SHA256SUMS.txt) |
| [0.1.0a43](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a43) | 2026-11-23 22:38:28 | Single-file Windows app | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a43/SHA256SUMS.txt) |
| [0.1.0a42](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a42) | 2026-11-23 21:39:49 | Separate 2D sketches and 3D geometry | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a42/SHA256SUMS.txt) |
| [0.1.0a40](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a40) | 2026-11-22 01:33:24 | Chinese typography on Windows | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a40/SHA256SUMS.txt) |
| [0.1.0a37](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a37) | 2026-11-21 16:42:00 | Molecule design in 2D and 3D | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a37/SHA256SUMS.txt) |
| [0.1.0a24](https://github.com/lightzfpwings/OrcaView/releases/tag/v0.1.0a24) | 2026-11-20 17:50:03 | First release with structure, input and result views | [SHA-256](https://github.com/lightzfpwings/OrcaView/releases/download/v0.1.0a24/SHA256SUMS.txt) |

[Back to Beta](#beta) · [User guide](README.en.md) · [MIT license](LICENSE) · [Third-party notices](https://github.com/lightzfpwings/OrcaView/releases/tag/third-party-sources)
