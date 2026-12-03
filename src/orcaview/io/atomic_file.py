"""Replace a named file only after every output byte has been written."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_bytes(path, data, *, overwrite=True):
    destination = Path(path)
    stream = NamedTemporaryFile(dir=destination.parent, prefix=".orcaview-", delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        if overwrite:
            temp.replace(destination)
        elif os.name == "nt":
            temp.rename(destination)
        else:
            os.link(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
