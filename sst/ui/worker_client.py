from __future__ import annotations

from typing import Any, Dict

from PySide6.QtCore import QTimer


class QtWorkerClient:
    def __init__(self, window: Any) -> None:
        self._window = window

    def start(self, *, job_id: str, request: Dict[str, Any]) -> None:
        # Defer to avoid starting/stopping QProcess from within readyRead handlers.
        def _deferred_start() -> None:
            try:
                self._window._start_worker_job(
                    job_id=job_id, request=dict(request), controller_mode=True
                )
            except RuntimeError:
                return

        QTimer.singleShot(
            0,
            _deferred_start,
        )

    def stop(self, *, job_id: str) -> None:
        try:
            self._window._request_stop(job_id=job_id)
        except RuntimeError:
            return


__all__ = ["QtWorkerClient"]
