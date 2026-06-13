from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Protocol

from sst.leaderboard import Leaderboard, signature_from_payload
from sst.run_modes import LiveNextReason, LivePhase, RunMode


def _now_ms() -> int:
    return int(time.time() * 1000)


class WorkerClient(Protocol):
    def start(self, *, job_id: str, request: Dict[str, Any]) -> None: ...
    def stop(self, *, job_id: str) -> None: ...


EventEmitter = Callable[[Dict[str, Any]], None]


@dataclass(frozen=True)
class _PendingNext:
    reason: LiveNextReason
    seed_old: int
    seed_new: int
    from_run_id: int
    to_run_id: int
    best_penalty_at_trigger: Optional[int]
    elapsed_since_first_solution_sec: Optional[float]


class RunController:
    """Run lifecycle + Top-N leaderboard for TEST/LIVE.

    Thread-safe core logic; UI should deliver worker messages on a single thread.
    """

    _LIVE_SMART_PERFECT_ZERO_DELAY_MS = 1000

    def __init__(
        self,
        *,
        worker: WorkerClient,
        emit: EventEmitter,
        now_ms: Callable[[], int] = _now_ms,
    ) -> None:
        self._worker = worker
        self._emit = emit
        self._now_ms = now_ms
        self._lock = threading.RLock()

        self._run_id = 0
        self._job_id: Optional[str] = None
        self._mode: Optional[RunMode] = None
        self._phase: LivePhase = LivePhase.STOPPED
        self._live_session_id = 0

        self._seed = 1
        self._top_n = 20
        self._auto_next_time_sec = 0
        self._auto_next_penalty = 0
        self._auto_next_time_base_sec = 0
        self._auto_next_time_step_sec = 0
        self._auto_next_time_max_sec = 0
        self._auto_next_penalty_base = 0
        self._auto_next_penalty_step = 0
        self._auto_next_penalty_max = 0

        # LIVE diversification session fields.
        self._session_bans: list[Dict[str, Any]] = []
        self._next_count: int = 0
        self._ban_count: int = 0

        self._leaderboard: Optional[Leaderboard] = None
        self._solution_id = 0
        self._solutions_seen_total = 0
        self._solutions_seen_unique = 0
        self._best_penalty_so_far: Optional[int] = None

        self._start_time_ms: Optional[int] = None
        self._first_solution_time_ms: Optional[int] = None
        self._last_solution_time_ms: Optional[int] = None
        self._last_best_update_time_ms: Optional[int] = None

        self._stop_requested = False
        self._pending_next: Optional[_PendingNext] = None
        self._live_idle = False

        self._base_request: Optional[Dict[str, Any]] = None

    def is_running(self) -> bool:
        with self._lock:
            if (
                self._is_live_mode(self._mode)
                and self._live_idle
                and not self._stop_requested
            ):
                # Live can remain active even when the underlying solve ended.
                return True
            return self._job_id is not None and not self._stop_requested

    def current_seed(self) -> int:
        with self._lock:
            return int(self._seed)

    def current_run_id(self) -> int:
        with self._lock:
            return int(self._run_id)

    def current_mode(self) -> Optional[RunMode]:
        with self._lock:
            return self._mode

    def current_phase(self) -> LivePhase:
        with self._lock:
            return self._phase

    @staticmethod
    def _is_live_mode(mode: Optional[RunMode]) -> bool:
        return mode in (RunMode.LIVE, RunMode.LIVE_DIVERSIFIED, RunMode.LIVE_SMART)

    @staticmethod
    def _uses_session_bans(mode: Optional[RunMode]) -> bool:
        return mode in (RunMode.LIVE_DIVERSIFIED, RunMode.LIVE_SMART)

    def start_test(
        self, *, base_request: Dict[str, Any], top_n: int, seed: int
    ) -> None:
        with self._lock:
            if self.is_running():
                raise RuntimeError("A run is already active.")
            base_solve = (
                base_request.get("solve") if isinstance(base_request, dict) else {}
            )
            requested_workers = None
            if (
                isinstance(base_solve, dict)
                and base_solve.get("num_search_workers") is not None
            ):
                try:
                    requested_workers = int(base_solve.get("num_search_workers"))
                except Exception:
                    requested_workers = None
            effective_workers = 1
            self._base_request = dict(base_request)
            self._mode = RunMode.TEST
            self._run_id += 1
            self._seed = int(seed)
            self._top_n = int(top_n)
            self._auto_next_time_sec = 0
            self._auto_next_penalty = 0
            self._phase = LivePhase.STOPPED
            self._live_idle = False
            self._reset_run_state_locked()
            self._start_time_ms = self._now_ms()

            job_id = self._new_job_id_locked()
            request = self._build_worker_request_locked(mode="test", seed=self._seed)
            self._worker.start(job_id=job_id, request=request)

            payload: Dict[str, Any] = {
                "run_id": self._run_id,
                "seed": self._seed,
                "top_n": self._top_n,
                "start_time_ms": self._start_time_ms,
            }
            payload["effective_num_search_workers"] = effective_workers
            if requested_workers is not None:
                payload["requested_num_search_workers"] = requested_workers
                if requested_workers != effective_workers:
                    payload["note"] = (
                        "TEST mode forces workers=1 due to OR-Tools limitations."
                    )

            self._emit({"type": "TEST_RUN_STARTED", "payload": payload})

    def start_live(
        self,
        *,
        base_request: Dict[str, Any],
        top_n: int,
        seed: int,
        auto_next_time_sec: int = 0,
        auto_next_penalty_threshold: int = 0,
        session_start: bool = True,
    ) -> None:
        with self._lock:
            if self.is_running():
                raise RuntimeError("A run is already active.")
            self._base_request = dict(base_request)
            self._mode = RunMode.LIVE
            if session_start:
                self._live_session_id += 1
                # Session reset for any live start.
                self._session_bans = []
                self._next_count = 0
                self._ban_count = 0
            self._run_id += 1
            self._seed = int(seed)
            self._top_n = int(top_n)
            self._auto_next_time_sec = int(auto_next_time_sec)
            self._auto_next_penalty = int(auto_next_penalty_threshold)
            self._auto_next_time_base_sec = int(auto_next_time_sec)
            self._auto_next_time_step_sec = 0
            self._auto_next_time_max_sec = 0
            self._auto_next_penalty_base = int(auto_next_penalty_threshold)
            self._auto_next_penalty_step = 0
            self._auto_next_penalty_max = 0
            self._phase = LivePhase.FINDING_FIRST
            self._live_idle = False
            self._reset_run_state_locked()
            self._start_time_ms = self._now_ms()

            job_id = self._new_job_id_locked()
            request = self._build_worker_request_locked(mode="live", seed=self._seed)
            self._worker.start(job_id=job_id, request=request)

            self._emit(
                {
                    "type": "LIVE_RUN_STARTED",
                    "payload": {
                        "run_id": self._run_id,
                        "seed": self._seed,
                        "top_n": self._top_n,
                        "auto_next_time_sec": self._auto_next_time_sec,
                        "auto_next_penalty": self._auto_next_penalty,
                        "start_time_ms": self._start_time_ms,
                        "session_id": self._live_session_id,
                        "mode": self._mode.value if self._mode else None,
                    },
                }
            )
            self._emit(
                {
                    "type": "LIVE_PHASE_CHANGED",
                    "payload": {"run_id": self._run_id, "phase": self._phase.value},
                }
            )

    def start_live_diversified(
        self,
        *,
        base_request: Dict[str, Any],
        top_n: int,
        seed: int,
        auto_next_time_base_sec: int = 0,
        auto_next_time_step_sec: int = 0,
        auto_next_time_max_sec: int = 0,
        auto_next_penalty_base: int = 0,
        auto_next_penalty_step: int = 0,
        auto_next_penalty_max: int = 0,
        session_start: bool = True,
    ) -> None:
        with self._lock:
            if self.is_running():
                raise RuntimeError("A run is already active.")
            self._base_request = dict(base_request)
            self._mode = RunMode.LIVE_DIVERSIFIED
            if session_start:
                self._live_session_id += 1
                self._session_bans = []
                self._next_count = 0
                self._ban_count = 0
            self._run_id += 1
            self._seed = int(seed)
            self._top_n = int(top_n)

            self._auto_next_time_base_sec = max(0, int(auto_next_time_base_sec))
            self._auto_next_time_step_sec = max(0, int(auto_next_time_step_sec))
            self._auto_next_time_max_sec = max(0, int(auto_next_time_max_sec))
            self._auto_next_penalty_base = max(0, int(auto_next_penalty_base))
            self._auto_next_penalty_step = max(0, int(auto_next_penalty_step))
            self._auto_next_penalty_max = max(0, int(auto_next_penalty_max))

            self._auto_next_time_sec = self._effective_time_sec_locked()
            self._auto_next_penalty = self._effective_penalty_locked()

            self._phase = LivePhase.FINDING_FIRST
            self._live_idle = False
            self._reset_run_state_locked()
            self._start_time_ms = self._now_ms()

            job_id = self._new_job_id_locked()
            request = self._build_worker_request_locked(
                mode="live_diversified", seed=self._seed
            )
            self._worker.start(job_id=job_id, request=request)

            self._emit(
                {
                    "type": "LIVE_RUN_STARTED",
                    "payload": {
                        "run_id": self._run_id,
                        "seed": self._seed,
                        "top_n": self._top_n,
                        "auto_next_time_sec": self._auto_next_time_sec,
                        "auto_next_penalty": self._auto_next_penalty,
                        "start_time_ms": self._start_time_ms,
                        "session_id": self._live_session_id,
                        "mode": self._mode.value if self._mode else None,
                        "next_count": int(self._next_count),
                        "ban_count": int(self._ban_count),
                        "auto_next_time_base_sec": int(self._auto_next_time_base_sec),
                        "auto_next_time_step_sec": int(self._auto_next_time_step_sec),
                        "auto_next_time_max_sec": int(self._auto_next_time_max_sec),
                        "auto_next_penalty_base": int(self._auto_next_penalty_base),
                        "auto_next_penalty_step": int(self._auto_next_penalty_step),
                        "auto_next_penalty_max": int(self._auto_next_penalty_max),
                        "bans_applied": int(len(self._session_bans)),
                    },
                }
            )
            self._emit(
                {
                    "type": "LIVE_PHASE_CHANGED",
                    "payload": {"run_id": self._run_id, "phase": self._phase.value},
                }
            )

    def start_live_smart(
        self,
        *,
        base_request: Dict[str, Any],
        top_n: int,
        seed: int,
        auto_next_time_sec: int = 20,
        auto_next_time_max_sec: int = 100,
        session_start: bool = True,
    ) -> None:
        with self._lock:
            if self.is_running():
                raise RuntimeError("A run is already active.")
            self._base_request = dict(base_request)
            self._mode = RunMode.LIVE_SMART
            if session_start:
                self._live_session_id += 1
                self._session_bans = []
                self._next_count = 0
                self._ban_count = 0
            self._run_id += 1
            self._seed = int(seed)
            self._top_n = int(top_n)

            self._auto_next_time_sec = max(0, int(auto_next_time_sec))
            self._auto_next_penalty = 0
            self._auto_next_time_base_sec = int(self._auto_next_time_sec)
            self._auto_next_time_step_sec = 0
            self._auto_next_time_max_sec = max(0, int(auto_next_time_max_sec))
            self._auto_next_penalty_base = 0
            self._auto_next_penalty_step = 0
            self._auto_next_penalty_max = 0

            self._phase = LivePhase.FINDING_FIRST
            self._live_idle = False
            self._reset_run_state_locked()
            self._start_time_ms = self._now_ms()

            job_id = self._new_job_id_locked()
            request = self._build_worker_request_locked(
                mode="live_smart", seed=self._seed
            )
            self._worker.start(job_id=job_id, request=request)

            self._emit(
                {
                    "type": "LIVE_RUN_STARTED",
                    "payload": {
                        "run_id": self._run_id,
                        "seed": self._seed,
                        "top_n": self._top_n,
                        "auto_next_time_sec": self._auto_next_time_sec,
                        "auto_next_time_max_sec": self._auto_next_time_max_sec,
                        "auto_next_penalty": 0,
                        "start_time_ms": self._start_time_ms,
                        "session_id": self._live_session_id,
                        "mode": self._mode.value if self._mode else None,
                        "next_count": int(self._next_count),
                        "ban_count": int(self._ban_count),
                        "bans_applied": int(len(self._session_bans)),
                    },
                }
            )
            self._emit(
                {
                    "type": "LIVE_PHASE_CHANGED",
                    "payload": {"run_id": self._run_id, "phase": self._phase.value},
                }
            )

    def stop(self) -> None:
        with self._lock:
            if self._job_id is None:
                if (
                    self._is_live_mode(self._mode)
                    and self._live_idle
                    and not self._stop_requested
                ):
                    self._live_idle = False
                    self._phase = LivePhase.STOPPED
                    stop_time_ms = self._now_ms()
                    self._emit(
                        {
                            "type": "LIVE_RUN_STOPPED",
                            "payload": {
                                "run_id": self._run_id,
                                "stop_time_ms": stop_time_ms,
                                "total_solutions_seen": self._solutions_seen_total,
                                "unique_solutions_seen": self._solutions_seen_unique,
                                "best_penalty": self._best_penalty_so_far,
                            },
                        }
                    )
                return
            self._stop_requested = True
            self._pending_next = None
            self._worker.stop(job_id=self._job_id)

    def next(self) -> None:
        with self._lock:
            if not self._is_live_mode(self._mode):
                return
            if self._job_id is None:
                if self._live_idle and not self._stop_requested:
                    self._trigger_next_locked(LiveNextReason.MANUAL)
                return
            reason = (
                LiveNextReason.NO_FEASIBLE_MANUAL
                if self._phase == LivePhase.FINDING_FIRST
                and self._first_solution_time_ms is None
                else LiveNextReason.MANUAL
            )
            self._trigger_next_locked(reason)

    def tick(self) -> None:
        """Call periodically (e.g. every 100-250ms) to evaluate auto-next triggers."""
        with self._lock:
            if not self._is_live_mode(self._mode) or self._stop_requested:
                return
            if self._job_id is None and not self._live_idle:
                return
            if self._pending_next is not None:
                return
            if self._first_solution_time_ms is None:
                return
            if self._best_penalty_so_far is None:
                return

            if self._mode == RunMode.LIVE_SMART:
                now = self._now_ms()
                if self._best_penalty_so_far == 0:
                    if self._last_best_update_time_ms is None:
                        return
                    elapsed_since_zero_ms = now - self._last_best_update_time_ms
                    if elapsed_since_zero_ms >= self._LIVE_SMART_PERFECT_ZERO_DELAY_MS:
                        self._trigger_next_locked(LiveNextReason.PERFECT_ZERO)
                    return
                if self._auto_next_time_max_sec > 0:
                    elapsed_since_first_ms = now - self._first_solution_time_ms
                    if elapsed_since_first_ms >= int(
                        self._auto_next_time_max_sec * 1000
                    ):
                        self._trigger_next_locked(LiveNextReason.TIME)
                        return
                if self._auto_next_time_sec <= 0:
                    return
                if self._last_best_update_time_ms is None:
                    return
                elapsed_ms = now - self._last_best_update_time_ms
                if elapsed_ms >= int(self._auto_next_time_sec * 1000):
                    self._trigger_next_locked(LiveNextReason.TIME)
                return

            if self._best_penalty_so_far == 0:
                self._trigger_next_locked(LiveNextReason.PERFECT_ZERO)
                return

            if (
                self._auto_next_penalty > 0
                and self._best_penalty_so_far <= self._auto_next_penalty
            ):
                self._trigger_next_locked(LiveNextReason.PENALTY)
                return

            if self._auto_next_time_sec > 0:
                now = self._now_ms()
                elapsed_ms = now - self._first_solution_time_ms
                if elapsed_ms >= int(self._auto_next_time_sec * 1000):
                    self._trigger_next_locked(LiveNextReason.TIME)

    def update_live_autonext(
        self, *, auto_next_time_sec: int, auto_next_penalty_threshold: int
    ) -> None:
        """Update LIVE auto-next criteria without restarting the solver/run."""
        with self._lock:
            if self._mode in (RunMode.LIVE_DIVERSIFIED, RunMode.LIVE_SMART):
                # Diversified/Smart use dedicated update methods.
                return
            self._auto_next_time_sec = int(auto_next_time_sec)
            self._auto_next_penalty = int(auto_next_penalty_threshold)

            if self._mode != RunMode.LIVE or self._stop_requested:
                return
            if self._job_id is None and not self._live_idle:
                return
            if self._pending_next is not None:
                return
            if self._first_solution_time_ms is None:
                return
            if self._best_penalty_so_far is None:
                return

            # Apply rules immediately; may trigger an immediate Next.
            if self._best_penalty_so_far == 0:
                self._trigger_next_locked(LiveNextReason.PERFECT_ZERO)
                return
            if (
                self._auto_next_penalty > 0
                and self._best_penalty_so_far <= self._auto_next_penalty
            ):
                self._trigger_next_locked(LiveNextReason.PENALTY)
                return
            if self._auto_next_time_sec > 0:
                now = self._now_ms()
                elapsed_ms = now - self._first_solution_time_ms
                if elapsed_ms >= int(self._auto_next_time_sec * 1000):
                    self._trigger_next_locked(LiveNextReason.TIME)

    def update_live_smart_autonext(
        self, *, auto_next_time_sec: int, auto_next_time_max_sec: int
    ) -> None:
        """Update LIVE (Smart) no-improvement timeout without restarting the solver/run."""
        with self._lock:
            if self._mode != RunMode.LIVE_SMART:
                return
            self._auto_next_time_sec = max(0, int(auto_next_time_sec))
            self._auto_next_time_base_sec = int(self._auto_next_time_sec)
            self._auto_next_time_max_sec = max(0, int(auto_next_time_max_sec))
            self._auto_next_penalty = 0

            if self._stop_requested:
                return
            if self._job_id is None and not self._live_idle:
                return
            if self._pending_next is not None:
                return
            if self._first_solution_time_ms is None:
                return
            if self._best_penalty_so_far is None:
                return
            if self._last_best_update_time_ms is None:
                return

            now = self._now_ms()
            if self._best_penalty_so_far == 0:
                elapsed_since_zero_ms = now - self._last_best_update_time_ms
                if elapsed_since_zero_ms >= self._LIVE_SMART_PERFECT_ZERO_DELAY_MS:
                    self._trigger_next_locked(LiveNextReason.PERFECT_ZERO)
                return
            if self._auto_next_time_max_sec > 0:
                elapsed_since_first_ms = now - self._first_solution_time_ms
                if elapsed_since_first_ms >= int(self._auto_next_time_max_sec * 1000):
                    self._trigger_next_locked(LiveNextReason.TIME)
                    return
            if self._auto_next_time_sec <= 0:
                return
            elapsed_since_best_ms = now - self._last_best_update_time_ms
            if elapsed_since_best_ms >= int(self._auto_next_time_sec * 1000):
                self._trigger_next_locked(LiveNextReason.TIME)

    def update_live_diversified_autonext(
        self,
        *,
        auto_next_time_base_sec: int,
        auto_next_time_step_sec: int,
        auto_next_time_max_sec: int,
        auto_next_penalty_base: int,
        auto_next_penalty_step: int,
        auto_next_penalty_max: int,
    ) -> None:
        """Update LIVE (Diversified) auto-next criteria without restarting the solver/run."""
        with self._lock:
            if self._mode != RunMode.LIVE_DIVERSIFIED:
                return

            self._auto_next_time_base_sec = max(0, int(auto_next_time_base_sec))
            self._auto_next_time_step_sec = max(0, int(auto_next_time_step_sec))
            self._auto_next_time_max_sec = max(0, int(auto_next_time_max_sec))
            self._auto_next_penalty_base = max(0, int(auto_next_penalty_base))
            self._auto_next_penalty_step = max(0, int(auto_next_penalty_step))
            self._auto_next_penalty_max = max(0, int(auto_next_penalty_max))

            # Apply to the current run immediately using current next_count.
            self._auto_next_time_sec = self._effective_time_sec_locked()
            self._auto_next_penalty = self._effective_penalty_locked()

            if self._stop_requested:
                return
            if self._job_id is None and not self._live_idle:
                return
            if self._pending_next is not None:
                return
            if self._first_solution_time_ms is None:
                return
            if self._best_penalty_so_far is None:
                return

            if self._best_penalty_so_far == 0:
                self._trigger_next_locked(LiveNextReason.PERFECT_ZERO)
                return
            if (
                self._auto_next_penalty > 0
                and self._best_penalty_so_far <= self._auto_next_penalty
            ):
                self._trigger_next_locked(LiveNextReason.PENALTY)
                return
            if self._auto_next_time_sec > 0:
                now = self._now_ms()
                elapsed_ms = now - self._first_solution_time_ms
                if elapsed_ms >= int(self._auto_next_time_sec * 1000):
                    self._trigger_next_locked(LiveNextReason.TIME)

    def on_worker_message(self, message: Dict[str, Any]) -> None:
        msg_type = str(message.get("type", ""))
        job_id = str(message.get("job_id", ""))

        with self._lock:
            if self._job_id is None or job_id != self._job_id:
                return
            if msg_type == "SOLUTION":
                if self._stop_requested:
                    return
                payload = message.get("payload", {})
                if not isinstance(payload, dict):
                    return
                self._handle_solution_locked(payload)
                return
            if msg_type == "IDLE":
                idle_payload = message.get("payload", {})
                if not isinstance(idle_payload, dict):
                    idle_payload = {}
                self._handle_idle_locked(idle_payload)
                return
            if msg_type == "DONE":
                done_payload = message.get("payload", {})
                if not isinstance(done_payload, dict):
                    done_payload = {}
                self._handle_done_locked(done_payload)
                return
            if msg_type == "ERROR":
                self._handle_done_locked({"status": "ERROR"})
                return

    def _reset_run_state_locked(self) -> None:
        self._leaderboard = Leaderboard(self._top_n)
        self._solution_id = 0
        self._solutions_seen_total = 0
        self._solutions_seen_unique = 0
        self._best_penalty_so_far = None
        self._start_time_ms = None
        self._first_solution_time_ms = None
        self._last_solution_time_ms = None
        self._last_best_update_time_ms = None
        self._stop_requested = False
        self._pending_next = None
        self._live_idle = False

    def _new_job_id_locked(self) -> str:
        self._job_id = str(uuid.uuid4())[:8]
        return self._job_id

    def _build_worker_request_locked(self, *, mode: str, seed: int) -> Dict[str, Any]:
        base = dict(self._base_request or {})
        solve = dict(base.get("solve") or {})
        solve["mode"] = str(mode)
        solve["random_seed"] = int(seed)
        # Critical contract flags interpreted by worker for TEST/LIVE.
        if str(mode).lower() == "test":
            solve["objective"] = "off"
            solve["stream_all_feasible"] = True
            # OR-Tools CP-SAT enumerate_all_solutions requires num_search_workers=1.
            requested_workers = solve.get("num_search_workers")
            try:
                requested_workers_i = int(requested_workers)
            except Exception:
                requested_workers_i = None
            if requested_workers_i is not None and requested_workers_i != 1:
                solve["num_search_workers_requested"] = requested_workers_i
            solve["num_search_workers"] = 1
            solve["workers_note"] = (
                "TEST mode forces workers=1 due to OR-Tools enumerate_all_solutions limitations."
            )
        mode_l = str(mode).lower()
        if mode_l in {"live", "live_diversified", "live_smart"}:
            solve["objective"] = "on"
            solve["stream_improvements_only"] = True
        if mode_l in {"live_diversified", "live_smart"}:
            solve["bans"] = deepcopy(self._session_bans)
            solve["next_count"] = int(self._next_count)
            solve["ban_count"] = int(self._ban_count)
            solve["auto_next_time_effective_sec"] = int(self._auto_next_time_sec)
            solve["auto_next_penalty_effective"] = int(self._auto_next_penalty)
            if mode_l == "live_smart":
                solve["auto_next_time_max_sec"] = int(self._auto_next_time_max_sec)
        base["solve"] = solve
        return base

    def _effective_time_sec_locked(self) -> int:
        effective = int(self._auto_next_time_base_sec) + int(self._next_count) * int(
            self._auto_next_time_step_sec
        )
        if int(self._auto_next_time_max_sec) > 0:
            effective = min(effective, int(self._auto_next_time_max_sec))
        return max(0, int(effective))

    def _effective_penalty_locked(self) -> int:
        effective = int(self._auto_next_penalty_base) + int(self._next_count) * int(
            self._auto_next_penalty_step
        )
        if int(self._auto_next_penalty_max) > 0:
            effective = min(effective, int(self._auto_next_penalty_max))
        return max(0, int(effective))

    def _panel_names_from_request_locked(self) -> list[str]:
        base = self._base_request or {}
        raw_panels = base.get("panels") or []
        names: list[str] = []
        if isinstance(raw_panels, list):
            for idx, panel in enumerate(raw_panels):
                if isinstance(panel, dict):
                    name = panel.get("name")
                    if name:
                        names.append(str(name))
                        continue
                names.append(f"P{idx + 1}")
        return names

    def _symmetry_line_from_request_locked(self) -> bool:
        base = self._base_request or {}
        artifacts = base.get("artifacts") or {}
        if isinstance(artifacts, dict):
            return bool(artifacts.get("symmetry_line", True))
        return True

    def _compute_soft_penalty(
        self, payload: Dict[str, Any]
    ) -> tuple[int, Dict[str, int]]:
        rule_report = payload.get("rule_report") or {}
        if isinstance(rule_report, dict) and rule_report:
            breakdown: Dict[str, int] = {}
            for name, entry in rule_report.items():
                if not isinstance(entry, dict):
                    continue
                breakdown[str(name)] = int(entry.get("penalty", 0) or 0)
            return int(sum(breakdown.values())), breakdown
        summary = payload.get("summary") or {}
        if isinstance(summary, dict) and summary.get("objective_value") is not None:
            return int(summary.get("objective_value")), {}
        if payload.get("objective_value") is not None:
            return int(payload.get("objective_value")), {}
        return 0, {}

    def _handle_solution_locked(self, payload: Dict[str, Any]) -> None:
        timestamp_ms = self._now_ms()
        if self._start_time_ms is None:
            self._start_time_ms = timestamp_ms

        self._solutions_seen_total += 1
        self._solution_id += 1

        if self._first_solution_time_ms is None:
            self._first_solution_time_ms = timestamp_ms
            if (
                self._is_live_mode(self._mode)
                and self._phase == LivePhase.FINDING_FIRST
            ):
                self._phase = LivePhase.IMPROVING_CURRENT
                self._emit(
                    {
                        "type": "LIVE_PHASE_CHANGED",
                        "payload": {"run_id": self._run_id, "phase": self._phase.value},
                    }
                )

        soft_total, soft_breakdown = self._compute_soft_penalty(payload)
        if self._best_penalty_so_far is None or soft_total < self._best_penalty_so_far:
            self._best_penalty_so_far = soft_total
            self._last_best_update_time_ms = timestamp_ms
            if self._is_live_mode(self._mode):
                self._emit(
                    {
                        "type": "LIVE_BEST_UPDATED",
                        "payload": {
                            "best_penalty_so_far": self._best_penalty_so_far,
                            "time_since_start": (
                                (timestamp_ms - self._start_time_ms) / 1000.0
                                if self._start_time_ms is not None
                                else 0.0
                            ),
                            "time_since_first_solution": (
                                (timestamp_ms - self._first_solution_time_ms) / 1000.0
                                if self._first_solution_time_ms is not None
                                else None
                            ),
                        },
                    }
                )

        self._last_solution_time_ms = timestamp_ms

        base = self._base_request or {}
        payload_for_ui = dict(payload)
        if "panel_names" not in payload_for_ui:
            payload_for_ui["panel_names"] = self._panel_names_from_request_locked()
        if "symmetry_line" not in payload_for_ui:
            payload_for_ui["symmetry_line"] = self._symmetry_line_from_request_locked()
        if "materials" not in payload_for_ui and isinstance(base, dict):
            payload_for_ui["materials"] = dict(base.get("materials") or {})
        payload_for_ui.setdefault("run_id", self._run_id)
        payload_for_ui.setdefault("seed", self._seed)
        payload_for_ui.setdefault("mode", self._mode.value if self._mode else None)
        payload_for_ui.setdefault("solution_id", self._solution_id)

        found_elapsed_ms: Optional[int] = None
        raw_found = payload_for_ui.get("found_elapsed_ms")
        if raw_found is not None:
            try:
                found_elapsed_ms = int(raw_found)
            except Exception:
                found_elapsed_ms = None
        if found_elapsed_ms is None and self._start_time_ms is not None:
            found_elapsed_ms = int(timestamp_ms - self._start_time_ms)
        if found_elapsed_ms is not None:
            payload_for_ui.setdefault("found_elapsed_ms", int(found_elapsed_ms))

        artifacts = base.get("artifacts") if isinstance(base, dict) else None
        if isinstance(artifacts, dict):
            out_dir = artifacts.get("output_dir")
            if isinstance(out_dir, str) and out_dir:
                payload_for_ui.setdefault("artifacts_dir", out_dir)
                payload_for_ui.setdefault(
                    "request_path", str(Path(out_dir) / "request.json")
                )
                payload_for_ui.setdefault(
                    "solution_dir",
                    str(Path(out_dir) / f"solution_{self._solution_id:04d}"),
                )

        if self._mode == RunMode.TEST:
            solve_cfg = base.get("solve") if isinstance(base, dict) else None
            if isinstance(solve_cfg, dict):
                try:
                    requested_workers = int(solve_cfg.get("num_search_workers", 1))
                except Exception:
                    requested_workers = 1
                if requested_workers != 1:
                    payload_for_ui.setdefault("streaming_notes", []).append(
                        "TEST mode forces workers=1 due to OR-Tools enumerate_all_solutions limitations."
                    )

        signature = signature_from_payload(payload_for_ui)
        status = "OPTIMAL" if soft_total == 0 else "FEASIBLE"

        entry = {
            "solution_id": self._solution_id,
            "timestamp_ms": timestamp_ms,
            "mode": self._mode.value if self._mode else None,
            "run_id": self._run_id,
            "seed": self._seed,
            "status": status,
            "soft_penalty_total": soft_total,
            "soft_breakdown": soft_breakdown,
            "hard_summary": 0,
            "signature": signature,
            "found_elapsed_ms": found_elapsed_ms,
            "payload": payload_for_ui,
        }

        leaderboard = self._leaderboard or Leaderboard(self._top_n)
        snapshot = leaderboard.add_solution(entry)
        self._leaderboard = leaderboard
        if not snapshot.is_duplicate:
            self._solutions_seen_unique += 1

        if self._mode == RunMode.TEST:
            out_payload: Dict[str, Any] = {
                "run_id": self._run_id,
                "solution_id": self._solution_id,
                "timestamp_ms": timestamp_ms,
                "soft_penalty_total": soft_total,
                "signature": signature,
                "payload": payload_for_ui,
            }
            if snapshot.changed:
                out_payload["leaderboard"] = snapshot.entries
            self._emit({"type": "TEST_SOLUTION_FOUND", "payload": out_payload})
        elif self._is_live_mode(self._mode):
            self._emit(
                {
                    "type": "LIVE_SOLUTION_FOUND",
                    "payload": {
                        "run_id": self._run_id,
                        "solution_id": self._solution_id,
                        "timestamp_ms": timestamp_ms,
                        "soft_penalty_total": soft_total,
                        "signature": signature,
                        "payload": payload_for_ui,
                        "leaderboard": snapshot.entries,
                    },
                }
            )

            # Evaluate auto-next triggers on solution arrival too.
            if (
                self._mode != RunMode.LIVE_SMART
                and self._pending_next is None
                and self._first_solution_time_ms is not None
            ):
                best = self._best_penalty_so_far
                if best == 0:
                    self._trigger_next_locked(LiveNextReason.PERFECT_ZERO)
                elif (
                    best is not None
                    and self._auto_next_penalty > 0
                    and best <= self._auto_next_penalty
                ):
                    self._trigger_next_locked(LiveNextReason.PENALTY)

    def _handle_done_locked(self, done_payload: Dict[str, Any]) -> None:
        stop_time_ms = self._now_ms()
        run_id = self._run_id
        mode = self._mode
        best_penalty = self._best_penalty_so_far
        total_seen = self._solutions_seen_total
        unique_seen = self._solutions_seen_unique

        pending_next = self._pending_next
        done_status = str(done_payload.get("status", "") or "")
        done_status_upper = done_status.strip().upper()
        unexpected_done_in_live = (
            self._is_live_mode(mode)
            and not self._stop_requested
            and pending_next is None
            and done_status_upper != "INFEASIBLE"
        )
        if unexpected_done_in_live:
            # Treat as idle-but-active; allow Next/Stop from user perspective.
            self._job_id = None
            self._stop_requested = False
            self._live_idle = True
            self._emit(
                {
                    "type": "LIVE_IDLE",
                    "payload": {
                        "run_id": run_id,
                        "status": done_status,
                        "elapsed_s": done_payload.get("elapsed_s"),
                        "solution_count": done_payload.get("solution_count"),
                    },
                }
            )
            return

        self._job_id = None
        self._stop_requested = False
        self._phase = LivePhase.STOPPED
        self._live_idle = False

        if mode == RunMode.TEST:
            self._emit(
                {
                    "type": "TEST_RUN_STOPPED",
                    "payload": {
                        "run_id": run_id,
                        "status": done_status,
                        "stop_time_ms": stop_time_ms,
                        "total_solutions_seen": total_seen,
                        "unique_solutions_seen": unique_seen,
                        "best_penalty": best_penalty,
                    },
                }
            )
            return

        if self._is_live_mode(mode):
            self._emit(
                {
                    "type": "LIVE_RUN_STOPPED",
                    "payload": {
                        "run_id": run_id,
                        "status": done_status,
                        "stop_time_ms": stop_time_ms,
                        "total_solutions_seen": total_seen,
                        "unique_solutions_seen": unique_seen,
                        "best_penalty": best_penalty,
                    },
                }
            )

        if pending_next is not None:
            # Immediately start the queued next run.
            self._pending_next = None
            self._run_id = pending_next.to_run_id - 1  # start_live increments
            if mode == RunMode.LIVE_DIVERSIFIED:
                self.start_live_diversified(
                    base_request=self._base_request or {},
                    top_n=self._top_n,
                    seed=pending_next.seed_new,
                    auto_next_time_base_sec=self._auto_next_time_base_sec,
                    auto_next_time_step_sec=self._auto_next_time_step_sec,
                    auto_next_time_max_sec=self._auto_next_time_max_sec,
                    auto_next_penalty_base=self._auto_next_penalty_base,
                    auto_next_penalty_step=self._auto_next_penalty_step,
                    auto_next_penalty_max=self._auto_next_penalty_max,
                    session_start=False,
                )
            elif mode == RunMode.LIVE_SMART:
                self.start_live_smart(
                    base_request=self._base_request or {},
                    top_n=self._top_n,
                    seed=pending_next.seed_new,
                    auto_next_time_sec=self._auto_next_time_sec,
                    auto_next_time_max_sec=self._auto_next_time_max_sec,
                    session_start=False,
                )
            else:
                self.start_live(
                    base_request=self._base_request or {},
                    top_n=self._top_n,
                    seed=pending_next.seed_new,
                    auto_next_time_sec=self._auto_next_time_sec,
                    auto_next_penalty_threshold=self._auto_next_penalty,
                    session_start=False,
                )

    def _handle_idle_locked(self, idle_payload: Dict[str, Any]) -> None:
        if not self._is_live_mode(self._mode):
            return
        idle_status = str(idle_payload.get("status", "") or "").strip().upper()
        if idle_status == "INFEASIBLE":
            # Treat infeasible-idle as a terminal stop so UI exits solving state.
            self._handle_done_locked(
                {
                    "status": "INFEASIBLE",
                    "elapsed_s": idle_payload.get("elapsed_s"),
                    "solution_count": idle_payload.get("solution_count"),
                }
            )
            return
        self._live_idle = True
        self._emit(
            {
                "type": "LIVE_IDLE",
                "payload": {
                    "run_id": self._run_id,
                    "status": idle_payload.get("status"),
                    "elapsed_s": idle_payload.get("elapsed_s"),
                    "solution_count": idle_payload.get("solution_count"),
                },
            }
        )

    def _trigger_next_locked(self, reason: LiveNextReason) -> None:
        if not self._is_live_mode(self._mode) or self._pending_next is not None:
            return
        if self._uses_session_bans(self._mode):
            best_entry: Optional[Dict[str, Any]] = None
            if self._leaderboard is not None:
                best_list = self._leaderboard.best_list()
                if best_list:
                    best_entry = best_list[0]
            if best_entry is not None:
                payload = best_entry.get("payload")
                no_good = payload.get("no_good") if isinstance(payload, dict) else None
                if (
                    isinstance(no_good, dict)
                    and "angle" in no_good
                    and "active" in no_good
                ):
                    self._session_bans.append(deepcopy(no_good))
                    self._ban_count += 1
            self._next_count += 1
        seed_old = int(self._seed)
        seed_new = seed_old + 1
        from_run_id = int(self._run_id)
        to_run_id = from_run_id + 1
        elapsed_since_first_solution_sec = None
        if self._first_solution_time_ms is not None:
            elapsed_since_first_solution_sec = (
                self._now_ms() - self._first_solution_time_ms
            ) / 1000.0
        pending = _PendingNext(
            reason=reason,
            seed_old=seed_old,
            seed_new=seed_new,
            from_run_id=from_run_id,
            to_run_id=to_run_id,
            best_penalty_at_trigger=self._best_penalty_so_far,
            elapsed_since_first_solution_sec=elapsed_since_first_solution_sec,
        )
        self._pending_next = pending
        self._emit(
            {
                "type": "LIVE_NEXT_TRIGGERED",
                "payload": {
                    "from_run_id": pending.from_run_id,
                    "to_run_id": pending.to_run_id,
                    "reason": pending.reason.value,
                    "seed_old": pending.seed_old,
                    "seed_new": pending.seed_new,
                    "best_penalty_at_trigger": pending.best_penalty_at_trigger,
                    "elapsed_since_first_solution_sec": pending.elapsed_since_first_solution_sec,
                },
            }
        )
        self._seed = seed_new
        if self._job_id is None:
            # Run is idle but active (solve ended). Start the next run immediately.
            stop_time_ms = self._now_ms()
            self._emit(
                {
                    "type": "LIVE_RUN_STOPPED",
                    "payload": {
                        "run_id": from_run_id,
                        "stop_time_ms": stop_time_ms,
                        "total_solutions_seen": self._solutions_seen_total,
                        "unique_solutions_seen": self._solutions_seen_unique,
                        "best_penalty": self._best_penalty_so_far,
                    },
                }
            )
            self._pending_next = None
            self._run_id = to_run_id - 1  # start_live increments
            self._live_idle = False
            if self._mode == RunMode.LIVE_DIVERSIFIED:
                self.start_live_diversified(
                    base_request=self._base_request or {},
                    top_n=self._top_n,
                    seed=seed_new,
                    auto_next_time_base_sec=self._auto_next_time_base_sec,
                    auto_next_time_step_sec=self._auto_next_time_step_sec,
                    auto_next_time_max_sec=self._auto_next_time_max_sec,
                    auto_next_penalty_base=self._auto_next_penalty_base,
                    auto_next_penalty_step=self._auto_next_penalty_step,
                    auto_next_penalty_max=self._auto_next_penalty_max,
                    session_start=False,
                )
            elif self._mode == RunMode.LIVE_SMART:
                self.start_live_smart(
                    base_request=self._base_request or {},
                    top_n=self._top_n,
                    seed=seed_new,
                    auto_next_time_sec=self._auto_next_time_sec,
                    auto_next_time_max_sec=self._auto_next_time_max_sec,
                    session_start=False,
                )
            else:
                self.start_live(
                    base_request=self._base_request or {},
                    top_n=self._top_n,
                    seed=seed_new,
                    auto_next_time_sec=self._auto_next_time_sec,
                    auto_next_penalty_threshold=self._auto_next_penalty,
                    session_start=False,
                )
            return

        self._stop_requested = True
        self._worker.stop(job_id=self._job_id)
