"""Construct the calculation inspector dock and connect its editing controls."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from orcaview.core.methods import METHOD_GROUPS, RESPONSE_FUNCTIONALS, method_spelling
from orcaview.core.models import SCF_CONVERGENCE
from orcaview.gui.block_options import BlockOptionsPanel
from orcaview.gui.inspector_controls import apply_inspector_control_style
from orcaview.gui.inspector_form import InspectorForm, InspectorLabel, InspectorScrollArea
from orcaview.gui.numeric_fields import IntegerField
from orcaview.i18n import tr

from .layout import add_dock


def _spin(window, minimum, maximum, value):
    control = IntegerField()
    control.setRange(minimum, maximum)
    control.setValue(value)
    control.valueChanged.connect(window._settings_changed)
    return control


def create_calculation_dock(window):
    panel = QWidget()
    panel.setObjectName("calculationInspector")
    apply_inspector_control_style(panel)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(16, 18, 16, 14)
    label = InspectorLabel(tr("Calculation settings"))
    label.setObjectName("heading")
    layout.addWidget(label)
    window.method_form = form = InspectorForm(spacing=12)
    window.method_group = QComboBox()
    for family in METHOD_GROUPS:
        window.method_group.addItem(tr(family), family)
    window.method = QComboBox()
    window.job = QComboBox()
    window.opt_convergence = QComboBox()
    window.basis = QComboBox()
    window.integral_approximation = QComboBox()
    auxiliary_labels = {"aux_j": tr("Coulomb fitting AuxJ"), "aux_jk": tr("Coulomb/exchange AuxJK"),
                        "aux_c": tr("Correlation fitting AuxC"), "cabs": tr("Complementary basis CABS")}
    window.auxiliary_bases = {name: QComboBox() for name in auxiliary_labels}
    window.pno_preset = QComboBox()
    window.dispersion = QComboBox()
    window.integration_grid = QComboBox()
    window.relativity = QComboBox()
    window.wavefunction = QComboBox()
    window.frozen_core = QComboBox()
    window.solvation_model = QComboBox()
    window.solvent = QComboBox()
    window.active_electrons = _spin(window, 0, 2147483647, 0)
    window.active_orbitals = _spin(window, 0, 2147483647, 0)
    for field in (window.active_electrons, window.active_orbitals):
        field.setSpecialValueText(tr("Not set"))
    window.nroots = _spin(window, 1, 2147483647, 5)
    window.reference_functional = QComboBox()
    window._fill_options(window.reference_functional, RESPONSE_FUNCTIONALS, "B3LYP", label=method_spelling)
    window.electron_channel = QComboBox()
    window.electron_channel.addItem(tr("Select a spin channel"), None)
    window.electron_channel.addItem("α · alpha", "alpha")
    window.electron_channel.addItem("β · beta", "beta")
    window.method_group.currentIndexChanged.connect(window._method_group_changed)
    window.method.currentIndexChanged.connect(window._method_changed)
    for control in (window.basis, window.integral_approximation):
        control.currentIndexChanged.connect(window._basis_or_approximation_changed)
    window.job.currentIndexChanged.connect(window._job_changed)
    window.solvation_model.currentIndexChanged.connect(window._solvation_changed)
    window.solvent.currentIndexChanged.connect(window._settings_changed)
    for control in (window.opt_convergence, window.reference_functional, window.electron_channel, window.pno_preset, window.dispersion,
                    window.integration_grid, window.relativity, window.wavefunction, window.frozen_core,
                    *window.auxiliary_bases.values()):
        control.currentIndexChanged.connect(window._settings_changed)
    window.charge = _spin(window, -100, 100, 0)
    window.scf_convergence = QComboBox()
    window._fill_options(window.scf_convergence, ("Auto", *SCF_CONVERGENCE), "Auto")
    window.scf_convergence.currentIndexChanged.connect(window._settings_changed)
    window.multiplicity = _spin(window, 1, 101, 1)
    window.cores = _spin(window, 1, 256, window.default_calculation.cores)
    window.maxcore = _spin(window, 1, 1048576, window.default_calculation.maxcore_mb)
    for label, control in [(tr("Method family"), window.method_group), (tr("Computational method"), window.method), (tr("Orbital basis set"), window.basis),
                           (tr("Job type"), window.job), (tr("Geometry convergence level"), window.opt_convergence)]:
        form.addRow(label, control)
    window.method_hint = QLabel(tr("Numerical frequencies require calculations at multiple displaced geometries. Cost increases with the number of atoms."))
    window.method_hint.setWordWrap(True)
    window.method_hint.setObjectName("muted")
    form.addRow(window.method_hint)
    for label, control in [(tr("Active electrons"), window.active_electrons), (tr("Active orbitals"), window.active_orbitals),
                           (tr("Reference functional"), window.reference_functional), (tr("Target roots"), window.nroots), (tr("Charge"), window.charge),
                           (tr("Spin multiplicity"), window.multiplicity), (tr("Electron spin channel"), window.electron_channel),
                           (tr("Reference wavefunction"), window.wavefunction), (tr("Scalar relativity"), window.relativity),
                           (tr("Integral approximation"), window.integral_approximation), (tr("SCF convergence preset"), window.scf_convergence),
                           (tr("Solvent model"), window.solvation_model),
                           (tr("Solvent"), window.solvent)]:
        form.addRow(label, control)
    for name, label in auxiliary_labels.items():
        form.addRow(label, window.auxiliary_bases[name])
    for label, control in [(tr("Dispersion correction"), window.dispersion), (tr("Numerical integration grid"), window.integration_grid),
                           (tr("Freeze core orbitals"), window.frozen_core), (tr("PNO accuracy"), window.pno_preset),
                           (tr("ORCA processes"), window.cores), (tr("Memory per process / MB"), window.maxcore)]:
        form.addRow(label, control)
    cores, memory = window.resources.recommend()
    window.resource_hint = InspectorLabel(tr("Startup recommendation: {cores} × {memory:,} MB per process",
                                          cores=cores, memory=memory))
    unknown = tr("Unknown")
    memory_mb = window.resources.memory_mb
    window.resource_hint.setToolTip(tr("CPU limit at startup: {cpus}\nAvailable memory at startup (MB): {memory}\n"
                                     "The recommendation targets up to 75% of detected available memory.",
                                     cpus=window.resources.cpu_limit or unknown,
                                     memory=f"{memory_mb:,}" if memory_mb is not None else unknown))
    window.memory_hint = InspectorLabel()
    window.memory_hint.setToolTip(tr("ORCA may use more memory than the configured total."))
    for hint in (window.resource_hint, window.memory_hint):
        hint.setObjectName("muted")
        form.addRow(hint)
    layout.addWidget(form)
    window.block_options = BlockOptionsPanel()
    window.block_options.changed.connect(window._settings_changed)
    layout.addWidget(window.block_options)
    window.validation = InspectorLabel(reserve_text=tr("● Geometry and electron count validated"))
    layout.addWidget(window.validation)
    window.export_button = QPushButton(tr("Export .inp"))
    window.export_button.setObjectName("primary")
    window.export_button.setStyleSheet("padding: 8px 4px;")
    window.export_button.clicked.connect(window.export_input)
    layout.addWidget(window.export_button)
    window.log_native_button = QPushButton(tr("Edit full log input…"))
    window.log_native_button.clicked.connect(window._edit_full_log_input)
    layout.addWidget(window.log_native_button)
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    layout.addWidget(line)
    window.selection = QLabel(tr("Select an atom to view its coordinates"))
    window.selection.setWordWrap(True)
    layout.addWidget(window.selection)
    layout.addStretch()
    scroll = InspectorScrollArea()
    scroll.setMinimumWidth(240)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(panel)
    window.inspector_dock = add_dock(window, tr("Properties and settings"), scroll, Qt.DockWidgetArea.RightDockWidgetArea)
