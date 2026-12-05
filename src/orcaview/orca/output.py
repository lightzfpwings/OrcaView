"""Extract normal termination, SCF convergence and geometry convergence independently."""

from dataclasses import dataclass
from typing import Optional, Tuple

from ._output_geometry import _finite
from ._output_rows import (
    ABNORMAL_END, ENERGY_HEADING, FINAL_ENERGY, JOB_DIRECTIVE, NORMAL_END, OPTIMIZATION_EVENT, SCF_EVENT,
    VERSION_ROW, OutputRows, calculation_after_termination,
)
from .log_sections import BANNER


@dataclass(frozen=True)
class OutputSummary:
    normal_termination: bool
    optimization_converged: Optional[bool]
    scf_converged: Optional[bool]
    final_energy_hartree: Optional[float]
    status: str
    warnings: Tuple[str, ...]


def parse_output(text: str, job_type: str = "SP", *, check=None) -> OutputSummary:
    """Summarize single-job output without parsing a compound or new_job task tree."""
    from ..core.methods import ALL_JOBS, FREQUENCY_JOBS, OPTIMIZATION_JOBS, PATH_JOBS
    if job_type not in ALL_JOBS:
        raise ValueError("Unknown job type")
    output = OutputRows(text.splitlines(), check)
    normal_lines = output.line_numbers("O", NORMAL_END)
    normal = bool(normal_lines)
    explicit_error = any(output.matches("OE", ABNORMAL_END))
    scf_events = output.convergence_events("SW", SCF_EVENT)
    scf_line, scf = scf_events[-1] if scf_events else (0, None)
    opt_events = output.convergence_events("TOM", OPTIMIZATION_EVENT)
    optimization = opt_events[-1][1] if opt_events else None
    energy_lines = output.line_numbers("F", ENERGY_HEADING)
    energy_line = energy_lines[-1] if energy_lines else 0
    warnings = []
    energy = None
    if energy_line:
        match = FINAL_ENERGY.fullmatch(output.rows[energy_line - 1])
        if match:
            try:
                energy = _finite(match[1])
            except ValueError:
                pass
            if match[2] and energy_line >= scf_line:
                scf = False
        if energy is None:
            warnings.append("The final single-point energy is not a finite Hartree value.")

    banners = output.line_numbers("O", BANNER)
    versions = output.line_numbers("P", VERSION_ROW)
    trailing = normal and calculation_after_termination(output.rows, normal_lines[-1])
    multiple_jobs = (len(normal_lines) > 1 or len(banners) > 1 or len(versions) > 1 or trailing
                     or any(output.matches("CJ$%|", JOB_DIRECTIVE)))
    if multiple_jobs:
        warnings.append("Multiple jobs or subsequent calculations were detected. Their dependencies have not been verified.")
    if explicit_error:
        warnings.append("Abnormal termination recorded")
    needs_optimization = job_type in OPTIMIZATION_JOBS
    has_frequency = job_type in FREQUENCY_JOBS
    is_path_job = job_type in PATH_JOBS
    if not normal:
        warnings.append("No ORCA normal termination marker was found. The file may be incomplete or the calculation may have failed.")
    if scf is False:
        warnings.append("The final explicit SCF status indicates nonconvergence.")
    if needs_optimization and optimization is not True:
        warnings.append("Geometry convergence was not confirmed.")
    if is_path_job:
        warnings.append("Check the transition-state imaginary frequency or the IRC endpoints for reaction path jobs.")
    if has_frequency:
        warnings.append("Frequency completeness and imaginary modes have not been verified for this frequency job.")
    if explicit_error:
        status = "failed"
    elif not normal:
        status = "incomplete"
    elif multiple_jobs:
        status = "needs_review"
    elif scf is False or (needs_optimization and optimization is False):
        status = "unconverged"
    elif needs_optimization and optimization is None:
        status = "needs_review"
    elif has_frequency or is_path_job or scf is None or energy is None:
        status = "needs_review"
    else:
        status = "completed"
    return OutputSummary(normal, optimization, scf, energy, status, tuple(warnings))
