"""Method and manual lookup, resource inspection and single-job summaries."""

from dataclasses import asdict, replace
import json
from pathlib import Path


def register_manual(parser_for):
    command = parser_for("manual")
    command.add_argument("query", nargs="*", help="Section number, method or keyword")
    command.set_defaults(handler=_manual)


def register_methods(parser_for):
    from orcaview.cli_calculation import approximation_flags
    from orcaview.core.methods import ALL_JOBS

    command = parser_for("methods")
    command.add_argument("method", nargs="?")
    command.add_argument("--job", choices=ALL_JOBS, default="SP")
    command.add_argument("--basis")
    command.add_argument("--ri", "--integral-approximation", dest="ri", default="Auto")
    command.add_argument("--blocks", action="store_true", help="List input block fields available for this method and job")
    approximation_flags(command)
    command.set_defaults(handler=_methods)


def register_inspect(parser_for):
    from orcaview.core.methods import ALL_JOBS

    command = parser_for("inspect")
    command.add_argument("output", type=Path)
    command.add_argument("--job", choices=ALL_JOBS, default="SP")
    command.set_defaults(handler=_inspect)


def register_resources(parser_for):
    parser_for("resources").set_defaults(handler=_resources)


def _manual(args):
    from orcaview.core.manual import lookup, PDF_URL, WEB_ROOT
    for number, title, path, page, _ in lookup(" ".join(args.query)):
        print(f"{number}  {title}\n  {WEB_ROOT}{path}\n  {PDF_URL}#page={page}")
    return 0


def _methods(args):
    from orcaview.cli_calculation import block_options
    from orcaview.core.block_options import available_options, validated_block_values
    from orcaview.core.integrals import auxiliary_options, basis_options, integral_options
    from orcaview.core.methods import (ACTIVE_SPACE_METHODS, ELECTRON_CHANNEL_METHODS, EXCITED_STATE_METHODS, METHODS,
                                       METHOD_GROUPS, REFERENCE_FUNCTIONAL_METHODS, RESPONSE_FUNCTIONALS,
                                       canonical_method, dispersion_options, frozen_core_options, method_spelling, opt_convergence_options, pno_options,
                                       reference_options)
    from orcaview.core.models import CalculationSpec
    from orcaview.core.solvation import MODEL_LABELS, SOLVENT_LABELS, SOLVENTS, solvation_options

    if args.method is None:
        if args.blocks:
            raise ValueError("--blocks requires a method, for example orcaview methods B3LYP --blocks")
        for family, names in METHOD_GROUPS.items():
            print(f"{family}  " + ", ".join(method_spelling(name) for name in names))
    else:
        from orcaview.core.integrals import grid_options, scalar_options
        name = canonical_method(args.method)
        bases = basis_options(name)
        basis = args.basis if args.basis is not None else (bases or ("def2-SVP",))[0]
        if args.job not in METHODS[name].job_types or args.ri not in integral_options(name, args.job):
            raise ValueError(f"{name} does not support the selected job and integral options")
        opt_levels = opt_convergence_options(args.job)
        if args.opt_convergence not in opt_levels:
            raise ValueError(f"{args.job} does not support optimization preset {args.opt_convergence!r}")
        if not bases and args.basis is not None:
            raise ValueError(f"{name} uses a built-in basis set. Omit --basis")
        models = solvation_options(name, args.job)
        if args.solvation not in models or (args.solvent is not None and args.solvent.lower() not in SOLVENTS.get(args.solvation, ())):
            raise ValueError("Incompatible method, job, solvent model or solvent name")
        print("Solvent model  " + ", ".join(MODEL_LABELS[model] for model in models))
        if args.solvation in SOLVENTS:
            print("Solvent  " + ", ".join(SOLVENT_LABELS[key] for key in SOLVENTS[args.solvation]))
        spec = CalculationSpec(method=name, job_type=args.job, basis=basis, integral_approximation=args.ri,
                               nroots=5 if name in EXCITED_STATE_METHODS else None,
                               solvation_model=args.solvation, solvent=args.solvent,
                               dispersion=args.dispersion, pno_preset=args.pno_preset, wavefunction=args.wavefunction,
                               opt_convergence=args.opt_convergence,
                               frozen_core=args.frozen_core, relativity=args.relativity, integration_grid=args.grid)
        if args.overrides:
            spec = replace(spec, block_options=block_options(spec, args.overrides))
            validated_block_values(spec)
        slots = auxiliary_options(name, basis, args.ri, spec.block_options)
        if len(opt_levels) > 1:
            print("Geometry convergence  " + ", ".join(level for level in opt_levels if " " not in level))
        for label, choices in (("Job", METHODS[name].job_types), ("Orbital basis set", bases or ("Built-in",)),
                               ("Integrals", integral_options(name, args.job)), *slots.items(),
                               ("Dispersion", dispersion_options(name)), ("PNO", pno_options(name)),
                               ("Reference wavefunction", reference_options(name, args.job)), ("Frozen core", frozen_core_options(name)),
                               ("Grid", grid_options(name, args.ri)), ("Relativity", scalar_options(name, basis))):
            print(f"{label}  " + ", ".join(choices))
        if name in ACTIVE_SPACE_METHODS:
            print("Active space  --active-electrons and --active-orbitals")
        if name in EXCITED_STATE_METHODS:
            print("Number of roots  --nroots")
        if name in REFERENCE_FUNCTIONAL_METHODS:
            print("Reference functional  " + ", ".join(method_spelling(value) for value in RESPONSE_FUNCTIONALS))
        if name in ELECTRON_CHANNEL_METHODS:
            print("Open-shell electron channel  --electron-channel alpha or beta")
        if args.blocks:
            for value, choices in ((args.dispersion, dispersion_options(name)), (args.pno_preset, pno_options(name)),
                                   (args.wavefunction, reference_options(name, args.job)), (args.frozen_core, frozen_core_options(name)),
                                   (args.relativity, scalar_options(name, basis)), (args.grid, grid_options(name, args.ri))):
                if value not in choices:
                    raise ValueError(f"{name} does not support {value!r}. Choices: " + ", ".join(choices))
            for option in available_options(spec):
                value = " / ".join(option.choices) if option.kind == "choice" else option.kind
                print(f"%{option.block}.{option.key}  {value}  {option.label}")
    return 0


def _inspect(args):
    from orcaview.orca.output import parse_output

    result = parse_output(args.output.read_text(encoding="utf-8", errors="replace"), args.job)
    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    return 0


def _resources(args):
    from orcaview.core.resource_defaults import TARGET_CORES, TARGET_MAXCORE_MB, detect_resources
    host = detect_resources()
    cores, maxcore = host.recommend()
    print(json.dumps({"cpu_limit": host.cpu_limit, "available_memory_mb": host.memory_mb,
                      "target": {"cores": TARGET_CORES, "maxcore_mb": TARGET_MAXCORE_MB},
                      "recommended": {"cores": cores, "maxcore_mb": maxcore, "total_mb": cores * maxcore}},
                     indent=2))
    return 0
