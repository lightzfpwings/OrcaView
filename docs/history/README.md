# Design and release history

The November 2026 prototype documents record the requirements, experiments and alternatives considered during early development. For the behavior of the released application, see the [current guides](../README.md).

| Historical record | Contents |
| --- | --- |
| [Beta 3 code audit, 5 December 2026](code-audit-2026-12-05.md) | Local audit, fixes, measured performance, test coverage and remaining work. |
| [Orbital validation in 0.1.0a76](validation-a76.md) | ORCA conversion, PySCF decomposition benchmarks and desktop package checks. |
| [Validation through 0.1.0a75](validation-a24-a75.md) | Release and preview checks from a24 through a75, with their original version and platform scope. |
| [Architecture](design/DESIGN.md) · [Roadmap](design/ROADMAP.md) | Geometry and document contracts, the proposed workspaces and staged implementation plan. |
| [GaussView comparison](design/GAUSSVIEW6_ALIGNMENT.md) | Interaction requirements and their original priorities. |
| [Post-processing design](design/POSTPROCESSING.md) · [Multiwfn engine proposal](design/MULTIWFN_ENGINE_DESIGN.md) | The original analysis design and the scientific inputs considered for a Fortran backend. |
| [Multiwfn research](design/research/) | Source review, manual mapping, dependencies and ORCA compatibility. |

Earlier releases retain their original snapshots. The [a26 verification archive](https://github.com/lightzfpwings/OrcaView/blob/v0.1.0a75/artifacts/public/OrcaView-verification-0.1.0a26.zip) and [a44 verification archive](https://github.com/lightzfpwings/OrcaView/blob/v0.1.0a75/artifacts/public/OrcaView-verification-0.1.0a44.zip) contain historical test revisions. The current tests and their compatibility fixtures are available as individual [source files](../../tests/).
