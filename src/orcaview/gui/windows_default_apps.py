"""Open Windows Settings for OrcaView's registered file types."""

import os
import sys

from PySide6.QtWidgets import QMessageBox

from orcaview.i18n import tr


def available():
    return sys.platform == "win32" and bool(os.environ.get("ORCAVIEW_PORTABLE_EXE"))


def open_default_apps(window):
    from orcaview.application.windows_associations import file_associations

    try:
        file_associations(open_settings=True)
    except (OSError, ValueError) as error:
        QMessageBox.warning(window, tr("Windows default apps"),
                            tr("Could not configure OrcaView file associations. {error}", error=error))
        return
    window.statusBar().showMessage(
        tr("In Windows Settings, choose OrcaView for the file types you want to open by default."), 8000)
