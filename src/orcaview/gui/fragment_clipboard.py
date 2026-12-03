"""Transfer a bonded molecule through the desktop clipboard."""

from PySide6.QtCore import QMimeData

from orcaview.editing.fragments import decode_fragment, encode_fragment, selected_fragment


FRAGMENT_MIME = "application/x-orcaview-molecule+json"


def copy_fragment(snapshot, selected, polymer_roles="", backbone_links=None):
    fragment = selected_fragment(snapshot, selected, polymer_roles, backbone_links)
    data = QMimeData()
    data.setData(FRAGMENT_MIME, encode_fragment(fragment))
    return data, len(fragment.atoms)


def read_fragment(mime):
    if mime is None or not mime.hasFormat(FRAGMENT_MIME):
        raise ValueError("The clipboard does not contain an OrcaView molecule.")
    try:
        return decode_fragment(bytes(mime.data(FRAGMENT_MIME)))
    except ValueError as exc:
        raise ValueError("The molecule on the clipboard could not be read.") from exc
