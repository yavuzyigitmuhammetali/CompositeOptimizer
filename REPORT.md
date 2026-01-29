# Streaming Run Modes (TEST/LIVE) — UI Stabilization Report

Date: 2026-01-29

## Summary

This change set implements and stabilizes two streaming run modes (**TEST** and **LIVE**) backed by a shared **Top‑N Live Leaderboard**, and fixes end‑to‑end UI wiring so the Qt UI updates live/near‑live as solutions arrive without freezing.

## UI Errors Found (Root Causes) + Fixes

1) **Crash on startup**: `AttributeError: 'MainWindow' object has no attribute '_run_controller'`
- Root cause: timer wiring referenced `_run_controller` before it was constructed.
- Fix: construct the controller before timers/signals are connected (`sst/ui/main_window.py`).

2) **Fragile event handling / UI exceptions**
- Root cause: controller/worker events were consumed as raw dicts without schema validation.
- Fix: add lightweight validation for worker IPC messages and controller run events; invalid messages are logged and ignored instead of crashing (`sst/ipc_validation.py`, `sst/ui/main_window.py`).

3) **LIVE “Next” lifecycle flicker/race potential**
- Root cause: UI teardown on `LIVE_RUN_STOPPED` could momentarily reset state during immediate Next→restart.
- Fix: add a “pending restart” guard so `LIVE_RUN_STOPPED` as part of a Next-triggered restart doesn’t tear down the UI (`sst/ui/main_window.py`).

## Behavior Contract Compliance Checklist

### Shared: Top‑N Live Leaderboard
- [x] **Entry fields**: `solution_id, timestamp_ms, mode, run_id, seed, status, soft_penalty_total, soft_breakdown, hard_summary, signature, payload`
  - Implemented in `sst/run_controller.py` (emitted via `TEST_SOLUTION_FOUND` / `LIVE_SOLUTION_FOUND`).
- [x] **Duplicate rule**: identical `signature` does not create a new row (deduped).
  - Implemented in `sst/leaderboard.py`.
- [x] **Top‑N ordering**: sort by `(soft_penalty_total asc, timestamp_ms asc, solution_id asc)` and trim to N.
  - Implemented in `sst/leaderboard.py`.
- [x] **Re-render only when changed**
  - Leaderboard change detection: `sst/leaderboard.py`
  - UI: table updates are fingerprint‑gated: `sst/ui/panels/results_panel.py`.
- [x] **Stable signature**: deterministic hash of solution content excluding ephemeral fields.
  - Implemented as SHA‑256 over the streamed `grid` content (`sst/leaderboard.py`).

### TEST Mode
- [x] **Objective OFF** (no minimize)
  - Worker: `enable_objective=False` (`sst/worker_main.py`)
  - Controller→worker contract flags: `solve.objective="off"`, `solve.stream_all_feasible=True` (`sst/run_controller.py`)
- [x] **No slicing/restarts/portfolio interventions** inside a run
  - Streaming modes run as a single CP‑SAT solve invocation with no host‑side slicing/restarts (`sst/worker_main.py`).
- [x] **Single run continues until Stop**
  - Stop terminates search via `solver.StopSearch()` (`sst/worker_main.py`) and controller emits `TEST_RUN_STOPPED` (`sst/run_controller.py`).
- [x] **Every feasible streamed** (enumerate all solutions)
  - Worker sets `enumerate_all_solutions=True` for TEST (`sst/worker_main.py`).
- [x] **Soft penalty computed on host/controller for ranking**
  - Controller computes from `rule_report` and populates `soft_penalty_total/soft_breakdown` (`sst/run_controller.py`).
- [x] **Events emitted**
  - `TEST_RUN_STARTED`, `TEST_SOLUTION_FOUND`, `TEST_RUN_STOPPED` (`sst/run_controller.py`).

### LIVE Mode
- [x] **Objective ON** (minimize soft penalty)
  - Worker uses objective-enabled solve (`sst/worker_main.py`).
  - Controller→worker contract flags: `solve.objective="on"`, `solve.stream_improvements_only=True` (`sst/run_controller.py`).
- [x] **Phases**
  - `FINDING_FIRST` → `IMPROVING_CURRENT` on first feasible (`sst/run_controller.py`).
- [x] **No slicing/restarts/portfolio interventions** inside a run
  - LIVE is a single continuous solve; Next is the only stop+restart boundary (`sst/run_controller.py`, `sst/worker_main.py`).
- [x] **Next semantics**
  - Next stops current run, increments seed by `+1`, starts a new run, and UI seed field updates (`sst/run_controller.py`, `sst/ui/main_window.py`).
  - Next before first feasible emits `NO_FEASIBLE_MANUAL` (`sst/run_controller.py`).
- [x] **Auto-next triggers**
  - TIME: starts after first feasible; triggers when elapsed since first feasible ≥ `AutoNextTimeSec` (`sst/run_controller.py`).
  - PENALTY: triggers when best penalty ≤ threshold (`sst/run_controller.py`).
  - PERFECT_ZERO: triggers immediately when best penalty is 0 regardless of thresholds (`sst/run_controller.py`).
- [x] **Events emitted**
  - `LIVE_RUN_STARTED`, `LIVE_PHASE_CHANGED`, `LIVE_SOLUTION_FOUND`, `LIVE_BEST_UPDATED` (recommended), `LIVE_NEXT_TRIGGERED`, `LIVE_RUN_STOPPED` (`sst/run_controller.py`).

## UI “Live / Near-live” Responsiveness

- Controller events are delivered via a Qt `Signal(dict)` so UI updates occur on the Qt main thread (`sst/ui/main_window.py`).
- Metric refresh is throttled (≈20 Hz) and the leaderboard table only updates when Top‑N changes (`sst/ui/main_window.py`, `sst/ui/panels/results_panel.py`).

## How To Run

### UI
- Start UI: `python -m sst.ui_main`
- TEST:
  - Select **TEST (Stream Feasible)**
  - Set `TopN` and `Seed`
  - Click **START TEST**, then **STOP**
- LIVE:
  - Select **LIVE (Improve + Next)**
  - Set `TopN`, `Seed`, optional `AutoNextTimeSec`, `AutoNextPenaltyThreshold`
  - Click **START LIVE**
  - Click **NEXT** (seed increments by +1 and a new run starts) or **STOP**

### Optional perf artifact write
- The benchmark test no longer writes into tracked `artifacts/` by default.
- To write `artifacts/perf/surface_rules_benchmark.json` intentionally: set `SST_WRITE_BENCH_ARTIFACTS=1`.

## Tests Added / Updated

- Leaderboard correctness + signature stability: `tests/test_leaderboard_live.py`
- RunController state machine (TEST/LIVE, Next, auto-next, stop): `tests/test_run_controller_modes.py`
- Worker IPC streaming smoke (LIVE stream + STOP): `tests/test_worker_ipc_live_stream.py`
- IPC validation unit tests: `tests/test_ipc_validation.py`
- Qt UI smoke tests (TEST start/stop, LIVE Next seed increment): `tests/test_ui_smoke_streaming_modes.py`
- Made perf benchmark hermetic (no tracked artifact writes): `tests/test_surface_rules_benchmark.py`

## Test Execution Evidence

Command:
```bash
pytest -q
```

Output:
```text
206 passed, 698 warnings in 12.49s
```

## Notes / Known Limitations

- OR-Tools emits deprecation warnings for `solve_with_solution_callback`; this is upstream and does not affect correctness.
- UI “elapsed” and counters are live, but some optional metrics (e.g., last-solution time) are currently logged rather than displayed as dedicated labels.

