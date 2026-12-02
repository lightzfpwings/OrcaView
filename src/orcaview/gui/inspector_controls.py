"""Windows combo-box subcontrols for the calculation inspector."""

from pathlib import Path

from PySide6.QtCore import QDir

from orcaview.gui import typography


def apply_inspector_control_style(panel):
    if not typography.WINDOWS:
        return
    # A Qt search path keeps QSS URLs valid inside Unicode install paths.
    QDir.setSearchPaths("orcaviewControls", [str(Path(__file__).with_name("assets"))])
    panel.setStyleSheet("""
        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: center right;
            width: 22px;
            background: transparent;
            border: none;
            border-top-right-radius: 3px; border-bottom-right-radius: 3px;
        }
        QComboBox::down-arrow {
            image: url(orcaviewControls:step-down.svg);
            width: 10px; height: 6px;
        }
        QComboBox::drop-down:hover { background: #F2E4E6; }
        QComboBox::drop-down:pressed { background: #E5CDD2; }
    """)
