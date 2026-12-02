"""Windows combo-box subcontrols for the calculation inspector."""

from orcaview.gui import typography
from orcaview.gui.numeric_fields import register_control_icons


def apply_inspector_control_style(panel):
    if not typography.WINDOWS:
        return
    register_control_icons()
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
