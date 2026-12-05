"""Build the main window menus, toolbars, docks and status bar."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QDockWidget, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSizePolicy, QTabWidget,
    QToolBar, QVBoxLayout, QWidget,
)

from orcaview import __version__
from orcaview.gui import typography
from orcaview.gui.design_panel import DesignPanel
from orcaview.gui.foundation_panel import FoundationPanel
from orcaview.gui.language_settings import LanguageDialog
from orcaview.gui.manual import ManualDialog
from orcaview.gui.orbital_panel import OrbitalPanel
from orcaview.gui.preview_tabs import InputPreview, PreviewTabBar
from orcaview.gui.project_navigation import ProjectNavigationTree
from orcaview.gui.view_controls import ViewControls
from orcaview.gui.viewport import MoleculeViewport
from orcaview.gui.workspace_transition import WorkspaceTabs
from orcaview.i18n import tr

STYLE = """
QMainWindow, QDialog, QWidget#calculationInspector, QScrollArea { background: #FAF7F2; }
QMainWindow::separator { background: #DDD5CB; width: 1px; height: 1px; }
QWidget#structureWorkspace { background: #FFFDFA; }
QWidget { color: #372F2D; font-size: 13px; selection-background-color: #904359; selection-color: white; }
QMenuBar, QMenu, QToolBar { background: #FFFDF9; }
QMenuBar { padding: 5px; border-bottom: 1px solid #DDD5CB; }
QMenu::item:selected, QMenuBar::item:selected { background: #F2E4E6; color: #904359; }
QToolBar { padding: 10px; spacing: 9px; border-bottom: 1px solid #DDD5CB; }
QPushButton { background: #FFFDF9; border: 1px solid #DDD5CB; border-radius: 5px; padding: 8px 13px; }
QPushButton:hover { background: #F2E4E6; border-color: #AB7884; }
QPushButton#primary { background: #904359; color: white; border-color: #904359; }
QPushButton#primary:hover { background: #79364B; }
QLabel#brand { font-size: 22px; font-weight: $heading_weight; color: #904359; padding-right: 20px; }
QLabel#platformBadge { color: #70635F; font-size: 12px; padding: 5px 10px; background: #FAF7F2; border-radius: 4px; }
QLabel#heading { font-size: 18px; font-weight: $section_weight; }
QLabel#muted { color: #70635F; }
/* Size native dock titles with the font that paints the Chinese glyphs. */
QDockWidget { font-weight: $section_weight; $dock_family }
QDockWidget::title { background: #FAF7F2; border-bottom: 1px solid #DDD5CB; padding: 9px; }
/* Qt sizes the title using twice the top inset. Leave the descenders and
   bottom divider room in that same row, including at fractional DPI. */
QDockWidget[sidePane="true"]::title { padding: 8px 9px 5px; }
QTreeWidget { background: #FAF7F2; border: none; padding: 10px 4px; }
QTreeWidget::item { padding: 7px 2px; }
QTreeWidget::item:selected, QTableWidget::item:selected { background: #F2E4E6; color: #904359; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit { padding: 6px; background: #FFFDF9; border: 1px solid #DDD5CB; border-radius: 4px; }
QComboBox QLineEdit, QSpinBox QLineEdit, QDoubleSpinBox QLineEdit { padding: 0; border: none; }
QComboBox QAbstractItemView { background: #FFFDF9; color: #372F2D; }
QTabWidget::pane { border: 1px solid #DDD5CB; background: #FFFDF9; }
QTabWidget#workspaceTabs::pane { border: none; border-top: 1px solid #DDD5CB; }
QTabWidget#workspaceTabs::tab-bar { alignment: left; }
QTabBar::tab { background: #FAF7F2; padding: 9px 22px; color: #70635F; }
QTabBar#workspaceTabBar::tab { padding: 7px 16px $workspace_tab_bottom; }
QTabBar#workspaceTabBar::tab:disabled { color: #908d89; }
QTabBar::tab:selected { background: #FFFDF9; color: #904359; border-top: 2px solid #904359; }
QTabWidget#inputOutputTabs::pane { border: none; background: #FFFDF9; }
QTabWidget#inputOutputTabs::tab-bar { alignment: left; }
QTabBar#previewTabBar::tab {
    margin: 0; padding: 7px 10px; border: none;
    border-top: 1px solid #DDD5CB; border-bottom: 1px solid #DDD5CB; border-right: 1px solid #DDD5CB;
}
QTabBar#previewTabBar::tab:last { border-right: none; }
QTabBar#previewTabBar::tab:selected { color: #76394D; background: #F2E4E6; border-bottom-color: #904359; }
QPlainTextEdit, QTextBrowser { border: none; background: #FFFDF9; padding: 9px; color: #372F2D; }
QTableWidget { background: #FFFDF9; alternate-background-color: #FAF7F2; border: 1px solid #DDD5CB; gridline-color: #DDD5CB; }
QTableWidget::item { padding: 5px; }
$header_rule
QHeaderView::section { background: #FAF7F2; border: none; padding: 8px 5px; font-weight: $section_weight; }
QPushButton:disabled, QPushButton#primary:disabled { color: #857976; background: #EFEAE4; border-color: #DDD5CB; }
QStatusBar { background: #FAF7F2; color: #70635F; border-top: 1px solid #DDD5CB; }
QStatusBar QLabel { color: #70635F; }
"""


def create_actions(window):
    def make_action(title, slot, shortcut=None):
        action = QAction(title, window)
        action.triggered.connect(slot)
        if shortcut:
            action.setShortcut(shortcut)
        return action

    menu = window.menuBar().addMenu(tr("File"))
    window.open_file_action = make_action(tr("Open file…"), window.open_file, "Ctrl+O")
    menu.addAction(window.open_file_action)
    download = make_action(tr("Download PDB or DNA…"), window.open_pdb_archive)
    window.open_file_action.enabledChanged.connect(download.setEnabled)
    menu.addAction(download)
    menu.addAction(make_action(tr("Open project…"), window.open_project))
    menu.addAction(make_action(tr("Save project…"), window.save_project_dialog, "Ctrl+S"))
    window.export_action = make_action(tr("Export ORCA input…"), window.export_input)
    window.native_editor_action = make_action(tr("Edit native ORCA input…"), window.open_native_input_editor)
    window.structure_image_action = make_action(tr("Export structure image…"), window.export_structure_image)
    window.structure_image_action.setObjectName("exportStructureImage")
    menu.addActions([window.export_action, window.structure_image_action, window.native_editor_action])
    menu.aboutToShow.connect(window._update_structure_image_action)
    window.import_action = make_action(tr("Import ORCA results…"), window.import_native_output)
    window.summary_action = make_action(tr("Read ORCA output summary…"), window.open_output)
    menu.addAction(window.import_action)
    menu.addAction(window.summary_action)
    view = window.menuBar().addMenu(tr("View"))
    window.fit_action = make_action(tr("Reset view"), window._fit_active_view)
    view.addAction(window.fit_action)
    labels = QAction(tr("Show all atom labels"), window)
    labels.setCheckable(True)
    labels.toggled.connect(window._toggle_labels)
    view.addAction(labels)
    window.labels_action = labels
    window.appearance_action = make_action(tr("Molecular appearance…"), window.show_appearance_dialog)
    view.addAction(window.appearance_action)
    view.addAction(make_action(tr("Interface language…"), lambda: LanguageDialog(window).exec()))
    calculation = window.menuBar().addMenu(tr("Calculation"))
    window.find_method_action = make_action(tr("Find method…"), window.find_method, "Ctrl+K")
    calculation.addAction(window.find_method_action)
    data_menu = window.menuBar().addMenu(tr("Data"))
    data_menu.addAction(make_action(tr("Result"), lambda: window.workspace_tabs.setCurrentWidget(window.foundation_panel)))
    data_menu.addAction(make_action(tr("Load M6 synthetic charge example"), window.load_analysis_demo))
    data_menu.addAction(make_action(tr("Load M1 atomic charge example"), window.load_foundation_demo))
    help_menu = window.menuBar().addMenu(tr("Help"))
    help_menu.addAction(make_action(tr("ORCA 6.1.1 manual…"), lambda: ManualDialog(window).exec()))
    window.update_action = make_action(tr("Check for Updates…"), window.show_update_dialog)
    window.update_action.setObjectName("checkForUpdateAction")
    window.update_action.setMenuRole(QAction.MenuRole.NoRole)
    help_menu.addAction(window.update_action)
    from orcaview.gui.windows_default_apps import available, open_default_apps

    if available():
        action = make_action(tr("Windows default apps…"), lambda: open_default_apps(window))
        action.setObjectName("windowsDefaultAppsAction")
        help_menu.addAction(action)
    help_menu.addAction(make_action(tr("About OrcaView"), lambda: QMessageBox.information(
        window, "OrcaView", tr("OrcaView {}\nORCA desktop pre- and postprocessor\n\nSupports XYZ, input templates, calculation logs and spectra.", __version__))))


def create_toolbars(window, platform_name, icon_path):
    window.file_toolbar = toolbar = QToolBar()
    toolbar.setMovable(False)
    window.addToolBar(toolbar)
    mark = QLabel()
    mark.setPixmap(QIcon(str(icon_path)).pixmap(QSize(32, 32), window.devicePixelRatioF()))
    toolbar.addWidget(mark)
    brand = QLabel("OrcaView")
    brand.setObjectName("brand")
    toolbar.addWidget(brand)
    for title, slot in [(tr("Open file"), window.open_file), (tr("Open project"), window.open_project),
                        (tr("Save project"), window.save_project_dialog)]:
        button = QPushButton(title)
        button.clicked.connect(slot)
        if slot == window.open_file:
            button.setToolTip(tr("Open a file or drag it onto the window."))
            window.open_file_action.enabledChanged.connect(button.setEnabled)
        toolbar.addWidget(button)
    import_button = QPushButton(tr("Import results"))
    import_button.setObjectName("primary")
    import_button.setToolTip(window.import_action.text())
    import_button.clicked.connect(window.import_action.trigger)
    window.import_action.changed.connect(lambda: import_button.setEnabled(window.import_action.isEnabled()))
    toolbar.addWidget(import_button)
    window.view_toolbar = toolbar = QToolBar()
    toolbar.setMovable(False)
    window.addToolBar(toolbar)
    controls = ViewControls(window._active_viewport)
    window.rotation_angle = controls.rotation_angle
    toolbar.addWidget(controls)
    spacer = QWidget()
    spacer.setSizePolicy(spacer.sizePolicy().Policy.Expanding, spacer.sizePolicy().Policy.Preferred)
    toolbar.addWidget(spacer)
    badge = QLabel(platform_name)
    badge.setObjectName("platformBadge")
    badge.setAccessibleName(tr("Platform"))
    toolbar.addWidget(badge)


def create_status_bar(window, versions):
    bar = window.statusBar()
    # A permanent strip keeps both corner labels visible while Qt displays
    # temporary messages. Qt still owns their lifetime and clear/timeout.
    strip = QWidget()
    layout = QHBoxLayout(strip)
    layout.setContentsMargins(8, 0, 8, 0)
    layout.setSpacing(12)
    system = QLabel(versions.system_version)
    system.setObjectName("systemVersion")
    system.setTextFormat(Qt.TextFormat.PlainText)
    system.setAccessibleName(tr("System version"))
    layout.addWidget(system)
    message = QLabel()
    message.setObjectName("statusMessage")
    message.setTextFormat(Qt.TextFormat.PlainText)
    message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    bar.messageChanged.connect(message.setText)
    layout.addWidget(message, 1)
    window.read_progress_bar = QProgressBar()
    window.read_progress_bar.setAccessibleName(tr("Output loading progress"))
    window.read_progress_bar.setFixedWidth(130)
    window.read_progress_bar.hide()
    layout.addWidget(window.read_progress_bar)
    window.pending_result_button = QPushButton(tr("Open the loaded file"))
    window.pending_result_button.clicked.connect(window._open_pending_result)
    layout.addWidget(window.pending_result_button)
    window.pending_result_button.hide()
    window.cancel_read_button = QPushButton(tr("Cancel reading"))
    window.cancel_read_button.clicked.connect(window._cancel_read)
    layout.addWidget(window.cancel_read_button)
    window.cancel_read_button.hide()
    software = QLabel(versions.software_version)
    software.setObjectName("softwareVersion")
    software.setAccessibleName(tr("OrcaView version and supported ORCA version"))
    layout.addWidget(software)
    bar.addPermanentWidget(strip, 1)


def add_dock(window, title, widget, area):
    dock = QDockWidget(title, window)
    if area in (Qt.DockWidgetArea.LeftDockWidgetArea, Qt.DockWidgetArea.RightDockWidgetArea):
        dock.setProperty("sidePane", True)
    dock.setWidget(widget)
    dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable | QDockWidget.DockWidgetFeature.DockWidgetFloatable)
    window.addDockWidget(area, dock)
    return dock


def create_navigation_dock(window):
    window.tree = ProjectNavigationTree()
    window.tree_dock = add_dock(window, tr("Project navigation"), window.tree, Qt.DockWidgetArea.LeftDockWidgetArea)


def _text_panel():
    panel = QPlainTextEdit()
    panel.setReadOnly(True)
    panel.setFont(typography.preview_font())
    return panel


def create_preview_dock(window):
    window.tabs = QTabWidget()
    window.tabs.setObjectName("inputOutputTabs")
    window.tabs.setTabBar(PreviewTabBar(window.tabs, window.workspace_tabs, window.tree_dock, window.inspector_dock))
    window.tabs.setDocumentMode(True)
    window.input_preview = InputPreview()
    window.input_preview.setFont(typography.preview_font())
    window.input_preview.editingFinished.connect(window._commit_preview_edit)
    window.input_preview.revertRequested.connect(window._revert_preview_edit)
    window.input_preview.textChanged.connect(window._preview_edited)
    # A short validation message and a full input deck share this viewport.
    window.input_preview.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
    window.output_summary = _text_panel()
    window.output_summary.setPlainText(tr("To view a single-job log, choose File → Read ORCA output summary.\nImport results to open single-point energies and atomic charges."))
    window.log = _text_panel()
    window.log.setPlainText(tr("OrcaView started.\nThe example structure is for demonstration. No calculation has been run."))
    for widget, name in [(window.input_preview, tr("ORCA input preview")), (window.output_summary, tr("Results summary")), (window.log, tr("Messages and log"))]:
        window.tabs.addTab(widget, name)
    window.bottom_dock = add_dock(window, tr("Input and results"), window.tabs, Qt.DockWidgetArea.BottomDockWidgetArea)
    window.bottom_dock.setObjectName("inputOutputDock")
    # The tabs label this panel. Collapse only its native dock title row.
    title_bar = QWidget(window.bottom_dock)
    title_bar.setFixedHeight(0)
    window.bottom_dock.setTitleBarWidget(title_bar)


def create_workspace_tabs(window):
    window.viewport = MoleculeViewport()
    center = QWidget()
    center.setObjectName("structureWorkspace")
    layout = QVBoxLayout(center)
    layout.setContentsMargins(16, 18, 16, 12)
    window.heading = QLabel()
    window.heading.setObjectName("heading")
    window.heading.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    window.heading.setTextFormat(Qt.TextFormat.PlainText)
    window.subtitle = QLabel(tr("Structure preview / interactive 3D prototype"))
    window.subtitle.setObjectName("muted")
    window.subtitle.setWordWrap(True)
    layout.addWidget(window.heading)
    layout.addWidget(window.subtitle)
    layout.addWidget(window.viewport, 1)
    window.workspace_tabs = WorkspaceTabs()
    window.workspace_tabs.setObjectName("workspaceTabs")
    window.workspace_tabs.tabBar().setObjectName("workspaceTabBar")
    window.input_page = center
    window.workspace_tabs.addTab(window.input_page, tr("Input"))
    window.design_panel = DesignPanel()
    window.design_panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    window.workspace_tabs.addTab(window.design_panel, tr("Design"))
    window.foundation_panel = FoundationPanel()
    window.orbital_panel = OrbitalPanel(window.workspace_tabs)
    window.orbital_panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    window._viewports = (window.viewport, window.design_panel.viewport, window.foundation_panel.viewport,
                       window.orbital_panel.viewport)
    window._apply_appearance(window.appearance_store.load())
    # Let the splitters inside the results page adapt to each animation frame.
    window.foundation_panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    window.workspace_tabs.addTab(window.foundation_panel, tr("Result"))
    orbital_index = window.workspace_tabs.addTab(window.orbital_panel, "Orbitals")
    window.workspace_tabs.setTabEnabled(orbital_index, False)
    window.orbital_panel.availability_changed.connect(window._orbital_availability_changed)
    window.setCentralWidget(window.workspace_tabs)
