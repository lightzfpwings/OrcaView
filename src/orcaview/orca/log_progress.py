"""Progress snapshots and cooperative cancellation for one ORCA output import."""

from concurrent.futures import CancelledError
from io import BytesIO
from itertools import islice
from os import fstat
from threading import Event, Lock


class LogReadProgress:
    def __init__(self):
        self.cancelled = Event()
        self._lock = Lock()
        self._state = ("Reading output file", 0)

    def check(self):
        if self.cancelled.is_set():
            raise CancelledError()

    def update(self, stage, percent):
        self.check()
        with self._lock:
            self._state = (stage, max(self._state[1], int(percent)))

    @property
    def state(self):
        with self._lock:
            return self._state

    def read(self, path, start=0, stop=25):
        with path.open("rb") as source, BytesIO() as result:
            size = max(1, fstat(source.fileno()).st_size)
            while True:
                self.update("Reading output file", start + (stop - start) * min(size, result.tell()) / size)
                block = source.read(1024 * 1024)
                if not block:
                    return result.getvalue()
                result.write(block)


def checked_rows(rows, check):
    """Keep normal synchronous reads fast and poll at bounded intervals on GUI imports."""
    if check is None:
        return iter(rows)

    def batches():
        it = iter(rows)
        for first in it:
            check()
            yield first
            yield from islice(it, 2047)
        check()

    return batches()
