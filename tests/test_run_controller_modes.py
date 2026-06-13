from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import pytest

from sst.run_controller import RunController
from sst.run_modes import LiveNextReason, RunMode


class FakeWorker:
    def __init__(self) -> None:
        self.starts: List[Tuple[str, Dict[str, Any]]] = []
        self.stops: List[str] = []

    def start(self, *, job_id: str, request: Dict[str, Any]) -> None:
        self.starts.append((job_id, dict(request)))

    def stop(self, *, job_id: str) -> None:
        self.stops.append(job_id)


@dataclass
class FakeClock:
    now: int = 0

    def now_ms(self) -> int:
        return int(self.now)

    def advance(self, ms: int) -> None:
        self.now += int(ms)


def _solution_payload(
    *, grid: List[List[str]], penalties: Dict[str, int]
) -> Dict[str, Any]:
    return {
        "grid": grid,
        "rule_report": {
            k: {"penalty": int(v), "count": 0} for k, v in penalties.items()
        },
    }


def _events_of(events: List[Dict[str, Any]], event_type: str) -> List[Dict[str, Any]]:
    return [e for e in events if e.get("type") == event_type]


def test_controller_test_mode_request_and_counters():
    worker = FakeWorker()
    clock = FakeClock(now=1_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_test(base_request={}, top_n=2, seed=7)
    assert worker.starts, "Worker must be started"
    job_id, req = worker.starts[-1]
    assert req["solve"]["mode"] == "test"
    assert req["solve"]["objective"] == "off"
    assert req["solve"]["random_seed"] == 7

    # Two unique solutions + one duplicate.
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )
    clock.advance(1)
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["90"]], penalties={"R1": 5}),
        }
    )
    clock.advance(1)
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["90"]], penalties={"R1": 5}),
        }
    )
    clock.advance(1)
    ctrl.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )

    stopped = _events_of(events, "TEST_RUN_STOPPED")
    assert stopped, f"events: {events}"
    payload = stopped[-1]["payload"]
    assert payload["status"] == "STOPPED"
    assert payload["total_solutions_seen"] == 3
    assert payload["unique_solutions_seen"] == 2
    assert payload["best_penalty"] == 5

    found = _events_of(events, "TEST_SOLUTION_FOUND")
    assert len(found) == 3
    leaderboard_updates = [
        e for e in found if isinstance(e.get("payload", {}).get("leaderboard"), list)
    ]
    assert leaderboard_updates, "At least one leaderboard update expected"
    last_board = leaderboard_updates[-1]["payload"]["leaderboard"]
    assert [row["soft_penalty_total"] for row in last_board] == [5, 10]


def test_controller_test_mode_forces_workers_one_and_emits_note():
    worker = FakeWorker()
    clock = FakeClock(now=1_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(
        worker=worker,
        emit=events.append,
        now_ms=clock.now_ms,
    )

    ctrl.start_test(base_request={"solve": {"num_search_workers": 8}}, top_n=2, seed=1)
    assert worker.starts
    _job_id, req = worker.starts[-1]
    assert req["solve"]["mode"] == "test"
    assert req["solve"]["num_search_workers"] == 1
    assert req["solve"]["num_search_workers_requested"] == 8

    started = _events_of(events, "TEST_RUN_STARTED")
    assert started
    payload = started[-1]["payload"]
    assert payload["effective_num_search_workers"] == 1
    assert payload["requested_num_search_workers"] == 8
    assert "forces workers=1" in str(payload.get("note", "")).lower()


def test_controller_solution_inherits_materials_from_base_request():
    worker = FakeWorker()
    clock = FakeClock(now=1_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    materials = {
        "units": {"modulus": "GPa", "length": "mm"},
        "cards": [
            {
                "id": "DEFAULT",
                "name": "Default UD",
                "E1": 135.0,
                "E2": 10.0,
                "G12": 5.0,
                "nu12": 0.3,
                "ply_thickness": 0.125,
            }
        ],
        "global_card_id": "DEFAULT",
    }

    ctrl.start_test(base_request={"materials": materials}, top_n=2, seed=7)
    job_id, _req = worker.starts[-1]

    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 1}),
        }
    )

    found = _events_of(events, "TEST_SOLUTION_FOUND")
    assert found
    payload = found[-1]["payload"]["payload"]
    assert payload["materials"] == materials


def test_controller_live_phase_and_manual_next_before_feasible():
    worker = FakeWorker()
    clock = FakeClock(now=10_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=0,
    )
    job_id, _ = worker.starts[-1]

    phases = _events_of(events, "LIVE_PHASE_CHANGED")
    assert phases and phases[-1]["payload"]["phase"] == "FINDING_FIRST"

    ctrl.next()
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert next_evts
    assert next_evts[-1]["payload"]["reason"] == LiveNextReason.NO_FEASIBLE_MANUAL.value
    assert worker.stops and worker.stops[-1] == job_id

    # Finish the old run; controller should start the next run immediately.
    clock.advance(1)
    ctrl.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )
    assert len(worker.starts) >= 2
    assert _events_of(events, "LIVE_RUN_STOPPED")
    assert _events_of(events, "LIVE_RUN_STARTED")[-1]["payload"]["seed"] == 2


def test_controller_live_manual_next_after_feasible():
    worker = FakeWorker()
    clock = FakeClock(now=20_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=5,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=0,
    )
    job_id, _ = worker.starts[-1]
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )
    assert (
        _events_of(events, "LIVE_PHASE_CHANGED")[-1]["payload"]["phase"]
        == "IMPROVING_CURRENT"
    )

    ctrl.next()
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert next_evts[-1]["payload"]["reason"] == LiveNextReason.MANUAL.value


def test_controller_live_auto_next_time_only_after_first_feasible():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=1,
        auto_next_penalty_threshold=0,
    )
    job_id, _ = worker.starts[-1]

    # Before first feasible => no TIME trigger.
    clock.advance(2_000)
    ctrl.tick()
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )

    clock.advance(1_000)
    ctrl.tick()
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert next_evts and next_evts[-1]["payload"]["reason"] == LiveNextReason.TIME.value


def test_controller_live_auto_next_penalty_and_perfect_zero():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=5,
    )
    job_id, _ = worker.starts[-1]

    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    # Improvement to threshold triggers PENALTY.
    clock.advance(1)
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["90"]], penalties={"R1": 5}),
        }
    )
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert (
        next_evts and next_evts[-1]["payload"]["reason"] == LiveNextReason.PENALTY.value
    )

    # PERFECT_ZERO triggers regardless of config.
    worker2 = FakeWorker()
    clock2 = FakeClock(now=0)
    events2: List[Dict[str, Any]] = []
    ctrl2 = RunController(worker=worker2, emit=events2.append, now_ms=clock2.now_ms)
    ctrl2.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=0,
    )
    job_id2, _ = worker2.starts[-1]
    ctrl2.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id2,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 0}),
        }
    )
    next2 = _events_of(events2, "LIVE_NEXT_TRIGGERED")
    assert next2 and next2[-1]["payload"]["reason"] == LiveNextReason.PERFECT_ZERO.value


def test_controller_stop_ignores_subsequent_solutions():
    worker = FakeWorker()
    clock = FakeClock(now=1_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_test(base_request={}, top_n=2, seed=1)
    job_id, _ = worker.starts[-1]
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )
    ctrl.stop()
    assert worker.stops and worker.stops[-1] == job_id

    # Must be ignored after stop request.
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["90"]], penalties={"R1": 5}),
        }
    )
    assert len(_events_of(events, "TEST_SOLUTION_FOUND")) == 1


def test_controller_live_autonext_set_time_applies_without_restart():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=0,
    )
    job_id, _ = worker.starts[-1]

    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert len(worker.starts) == 1

    ctrl.update_live_autonext(auto_next_time_sec=2, auto_next_penalty_threshold=0)
    assert len(worker.starts) == 1, "SET must not restart the solver"

    clock.advance(1999)
    ctrl.tick()
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    clock.advance(1)
    ctrl.tick()
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert next_evts and next_evts[-1]["payload"]["reason"] == LiveNextReason.TIME.value


def test_controller_live_autonext_set_penalty_can_trigger_immediately():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=0,
    )
    job_id, _ = worker.starts[-1]

    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    ctrl.update_live_autonext(auto_next_time_sec=0, auto_next_penalty_threshold=10)
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert (
        next_evts and next_evts[-1]["payload"]["reason"] == LiveNextReason.PENALTY.value
    )
    assert worker.stops and worker.stops[-1] == job_id


def test_controller_live_diversified_next_bans_best_and_steps_thresholds():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live_diversified(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_base_sec=10,
        auto_next_time_step_sec=5,
        auto_next_time_max_sec=12,
        auto_next_penalty_base=0,
        auto_next_penalty_step=10,
        auto_next_penalty_max=105,
    )
    job_id, req = worker.starts[-1]
    assert req["solve"]["mode"] == "live_diversified"
    assert req["solve"].get("bans") == []
    assert req["solve"]["auto_next_time_effective_sec"] == 10
    assert req["solve"]["auto_next_penalty_effective"] == 0

    started = _events_of(events, "LIVE_RUN_STARTED")[-1]["payload"]
    assert started["mode"] == RunMode.LIVE_DIVERSIFIED.value
    assert started["next_count"] == 0
    assert started["ban_count"] == 0
    assert started["bans_applied"] == 0
    assert started["auto_next_time_sec"] == 10
    assert started["auto_next_penalty"] == 0

    best_no_good = {"angle": [1], "active": [[1]]}
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                **_solution_payload(grid=[["0"]], penalties={"R1": 10}),
                "no_good": {"angle": [0], "active": [[1]]},
            },
        }
    )
    clock.advance(1)
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                **_solution_payload(grid=[["90"]], penalties={"R1": 5}),
                "no_good": best_no_good,
            },
        }
    )

    ctrl.next()
    assert worker.stops and worker.stops[-1] == job_id

    clock.advance(1)
    ctrl.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )

    _new_job_id, new_req = worker.starts[-1]
    assert new_req["solve"]["mode"] == "live_diversified"
    assert new_req["solve"]["bans"] == [best_no_good]
    assert new_req["solve"]["auto_next_time_effective_sec"] == 12
    assert new_req["solve"]["auto_next_penalty_effective"] == 10

    started2 = _events_of(events, "LIVE_RUN_STARTED")[-1]["payload"]
    assert started2["next_count"] == 1
    assert started2["ban_count"] == 1
    assert started2["bans_applied"] == 1
    assert started2["auto_next_time_sec"] == 12
    assert started2["auto_next_penalty"] == 10


def test_controller_live_diversified_next_without_feasible_increments_next_count_no_ban():
    worker = FakeWorker()
    clock = FakeClock(now=10_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live_diversified(
        base_request={},
        top_n=3,
        seed=5,
        auto_next_time_base_sec=10,
        auto_next_time_step_sec=5,
        auto_next_time_max_sec=12,
        auto_next_penalty_base=100,
        auto_next_penalty_step=10,
        auto_next_penalty_max=105,
    )
    job_id, _req = worker.starts[-1]

    ctrl.next()
    assert worker.stops and worker.stops[-1] == job_id
    assert (
        _events_of(events, "LIVE_NEXT_TRIGGERED")[-1]["payload"]["reason"]
        == LiveNextReason.NO_FEASIBLE_MANUAL.value
    )

    clock.advance(1)
    ctrl.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )

    started2 = _events_of(events, "LIVE_RUN_STARTED")[-1]["payload"]
    assert started2["mode"] == RunMode.LIVE_DIVERSIFIED.value
    assert started2["next_count"] == 1
    assert started2["ban_count"] == 0
    assert started2["bans_applied"] == 0
    assert started2["auto_next_time_sec"] == 12  # capped at max
    assert started2["auto_next_penalty"] == 105  # capped at max


def test_controller_live_smart_waits_for_no_improvement_window():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live_smart(base_request={}, top_n=3, seed=1, auto_next_time_sec=2)
    job_id, req = worker.starts[-1]
    assert req["solve"]["mode"] == "live_smart"
    assert req["solve"].get("bans") == []
    assert req["solve"]["auto_next_time_effective_sec"] == 2
    assert req["solve"]["auto_next_time_max_sec"] == 100

    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    clock.advance(1_999)
    ctrl.tick()
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    clock.advance(1)
    ctrl.tick()
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert next_evts
    assert next_evts[-1]["payload"]["reason"] == LiveNextReason.TIME.value


def test_controller_live_smart_perfect_zero_auto_next_uses_safety_delay():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live_smart(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_time_max_sec=0,
    )
    job_id, _req = worker.starts[-1]

    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 0}),
        }
    )
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    clock.advance(999)
    ctrl.tick()
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    clock.advance(1)
    ctrl.tick()
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert next_evts
    assert next_evts[-1]["payload"]["reason"] == LiveNextReason.PERFECT_ZERO.value


def test_controller_live_smart_improvement_resets_timeout_and_bans_best():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live_smart(base_request={}, top_n=3, seed=5, auto_next_time_sec=2)
    job_id, _req = worker.starts[-1]

    first_no_good = {"angle": [0], "active": [[1]]}
    best_no_good = {"angle": [1], "active": [[1]]}
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                **_solution_payload(grid=[["0"]], penalties={"R1": 10}),
                "no_good": first_no_good,
            },
        }
    )

    clock.advance(1_500)
    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": {
                **_solution_payload(grid=[["90"]], penalties={"R1": 5}),
                "no_good": best_no_good,
            },
        }
    )

    clock.advance(1_999)
    ctrl.tick()
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    clock.advance(1)
    ctrl.tick()
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert next_evts
    assert next_evts[-1]["payload"]["reason"] == LiveNextReason.TIME.value
    assert worker.stops and worker.stops[-1] == job_id

    clock.advance(1)
    ctrl.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "STOPPED"}}
    )

    _new_job_id, new_req = worker.starts[-1]
    assert new_req["solve"]["mode"] == "live_smart"
    assert new_req["solve"]["bans"] == [best_no_good]
    assert new_req["solve"]["auto_next_time_effective_sec"] == 2
    assert new_req["solve"]["auto_next_time_max_sec"] == 100
    assert new_req["solve"]["auto_next_penalty_effective"] == 0

    started2 = _events_of(events, "LIVE_RUN_STARTED")[-1]["payload"]
    assert started2["mode"] == RunMode.LIVE_SMART.value
    assert started2["next_count"] == 1
    assert started2["ban_count"] == 1
    assert started2["bans_applied"] == 1
    assert started2["auto_next_time_sec"] == 2
    assert started2["auto_next_penalty"] == 0


def test_controller_live_smart_max_improve_time_from_first_solution():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live_smart(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=20,
        auto_next_time_max_sec=3,
    )
    job_id, req = worker.starts[-1]
    assert req["solve"]["auto_next_time_max_sec"] == 3

    ctrl.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "payload": _solution_payload(grid=[["0"]], penalties={"R1": 10}),
        }
    )
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    clock.advance(2_999)
    ctrl.tick()
    assert not _events_of(events, "LIVE_NEXT_TRIGGERED")

    clock.advance(1)
    ctrl.tick()
    next_evts = _events_of(events, "LIVE_NEXT_TRIGGERED")
    assert next_evts
    assert next_evts[-1]["payload"]["reason"] == LiveNextReason.TIME.value


def test_controller_live_standard_request_has_no_bans():
    worker = FakeWorker()
    clock = FakeClock(now=0)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=0,
    )
    _job_id, req = worker.starts[-1]
    assert req["solve"]["mode"] == "live"
    assert "bans" not in req["solve"]


def test_controller_live_infeasible_done_emits_stopped_not_idle():
    worker = FakeWorker()
    clock = FakeClock(now=50_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=0,
    )
    job_id, _ = worker.starts[-1]
    ctrl.on_worker_message(
        {"type": "DONE", "job_id": job_id, "payload": {"status": "INFEASIBLE"}}
    )

    stopped = _events_of(events, "LIVE_RUN_STOPPED")
    assert stopped
    assert stopped[-1]["payload"]["status"] == "INFEASIBLE"
    assert not _events_of(events, "LIVE_IDLE")


def test_controller_live_infeasible_idle_emits_stopped_not_idle():
    worker = FakeWorker()
    clock = FakeClock(now=60_000)
    events: List[Dict[str, Any]] = []
    ctrl = RunController(worker=worker, emit=events.append, now_ms=clock.now_ms)

    ctrl.start_live(
        base_request={},
        top_n=3,
        seed=1,
        auto_next_time_sec=0,
        auto_next_penalty_threshold=0,
    )
    job_id, _ = worker.starts[-1]
    ctrl.on_worker_message(
        {"type": "IDLE", "job_id": job_id, "payload": {"status": "INFEASIBLE"}}
    )

    stopped = _events_of(events, "LIVE_RUN_STOPPED")
    assert stopped
    assert stopped[-1]["payload"]["status"] == "INFEASIBLE"
    assert not _events_of(events, "LIVE_IDLE")
