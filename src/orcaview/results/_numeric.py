"""Shared optional NumPy support and cancellation for numerical calculations."""

from concurrent.futures import CancelledError

try:
    import numpy as np
except ImportError:
    np = None


def _check_cancel(event):
    if event is not None and event.is_set():
        raise CancelledError()
