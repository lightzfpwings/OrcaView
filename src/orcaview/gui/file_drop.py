"""Open file-manager drops on the workspace and its floating docks."""

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QApplication, QInputDialog, QWidget

from orcaview.application.structure_import import open_file_format
from orcaview.i18n import tr


def _document_paths(mime):
    paths = {}
    for url in mime.urls():
        if not url.isLocalFile():
            continue
        path = Path(url.toLocalFile())
        try:
            open_file_format(path)
            if path not in paths and path.is_file():
                paths[path] = None
        except (OSError, ValueError):
            continue
    return tuple(paths)


class WorkspaceFileDrop(QObject):
    def __init__(self, window, docks):
        super().__init__(window)
        self.window = window
        self._paths = ()
        for widget in (window, *docks):
            widget.setAcceptDrops(True)
            widget.installEventFilter(self)

    def _ready(self):
        return (self.window.isVisible() and self.window.open_file_action.isEnabled()
                and QApplication.activeModalWidget() is None)

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind in (QEvent.Type.Show, QEvent.Type.WinIdChange) and isinstance(watched, QWidget):
            # Intercept the native window's file drops before Qt offers them to
            # child editors. Floating and re-docking can recreate the handle.
            handle = watched.windowHandle()
            if handle is not None:
                handle.installEventFilter(self)
            return False
        if kind not in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            return False
        mime = event.mimeData()
        if not mime.hasUrls():
            return False
        if kind != QEvent.Type.DragMove:
            self._paths = _document_paths(mime)
        actions = event.possibleActions()
        copy, link = Qt.DropAction.CopyAction, Qt.DropAction.LinkAction
        if not self._paths or not self._ready() or not actions & (copy | link):
            event.ignore()
            return True
        event.setDropAction(copy if actions & copy else link)
        event.accept()
        if kind == QEvent.Type.Drop:
            paths = self._paths
            self._paths = ()
            # Finish the native drag before opening a modal dialog.
            QTimer.singleShot(0, self, lambda: self._open(paths))
        return True

    def _open(self, paths):
        if not self._ready():
            return
        path = paths[0]
        if len(paths) > 1:
            selected, ok = QInputDialog.getItem(
                self.window, tr("Open file"), tr("Choose one of the dropped files to open."),
                [str(item) for item in paths], 0, False,
            )
            if not ok:
                return
            path = Path(selected)
        self.window.open_file_path(path)
