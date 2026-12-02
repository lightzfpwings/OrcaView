"""Coalesce spectrum sampling requests on the Qt thread pool."""

from __future__ import annotations


from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from orcaview.i18n import tr


class _Completion(QObject):
    done = Signal(object, object, str)


class _SampleJob(QRunnable):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.completion = _Completion()

    def run(self):
        p = self.settings
        try:
            profile = p.sampled()
        except (ValueError, ArithmeticError) as exc:
            self.completion.done.emit(self, p, str(exc))
        else:
            self.completion.done.emit(self, profile, "")


class ProfileSampler(QObject):
    """Coalesce changes to expensive plots and ignore superseded calculations."""

    ready = Signal(object, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.running = self.latest = None

    def cancel(self):
        self.latest = None

    def request(self, settings):
        self.latest = job = _SampleJob(settings)
        job.completion.done.connect(self._finished)
        if len(settings.source.peaks) < 128:
            job.run()
        elif self.running is None:
            self.running = job
            QThreadPool.globalInstance().start(job)

    @Slot(object, object, str)
    def _finished(self, job, profile, error):
        if self.running is job:
            self.running = None
        if self.latest is job:
            self.latest = None
            self.ready.emit(profile, tr(error) if error else "")
        elif self.running is None and self.latest is not None:
            self.running = self.latest
            QThreadPool.globalInstance().start(self.running)
