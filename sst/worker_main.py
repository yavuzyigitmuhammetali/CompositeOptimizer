from __future__ import annotations

import json
import sys
import threading
import time
from typing import Any, Dict, List, Optional

from sst.api.basic_mode_service import solve_basic_mode
from sst.model.types import CountsSemantics
from sst.solve import SSTProblem
from sst.solve.validation import InputValidator


from ortools.sat.python import cp_model
from sst.model.types import ANGLE_STRINGS


_stdout_lock = threading.Lock()
_job_lock = threading.Lock()
_active_job: Optional["_JobRunner"] = None


def _write_message(message: Dict[str, Any]) -> None:
    """Write a JSON message to stdout."""
    line = json.dumps(message)
    with _stdout_lock:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()


def _send_progress(
    job_id: str,
    stage: str,
    msg: str,
    elapsed_s: float = 0.0,
    best_score: Optional[int] = None,
) -> None:
    """Send a PROGRESS message."""
    payload: Dict[str, Any] = {
        "stage": stage,
        "msg": msg,
        "elapsed_s": elapsed_s,
    }
    if best_score is not None:
        payload["best_score"] = best_score
    _write_message(
        {
            "type": "PROGRESS",
            "job_id": job_id,
            "payload": payload,
        }
    )


def _send_solution(job_id: str, rank: int, sol: Dict[str, Any]) -> None:
    """Send a SOLUTION message."""
    summary = {
        "status": sol.get("status"),
        "objective_value": sol.get("objective_value"),
    }
    _write_message(
        {
            "type": "SOLUTION",
            "job_id": job_id,
            "rank": rank,
            "payload": {
                "summary": summary,
                "grid": sol.get("grid"),
                "no_good": sol.get("no_good"),
                "rule_report": sol.get("rule_report"),
                "metrics": sol.get("metrics"),
                "artifacts": sol.get("artifacts", {}),
                "found_elapsed_ms": sol.get("found_elapsed_ms"),
            },
        }
    )


def _send_idle(
    job_id: str, *, status: str, solution_count: Optional[int], elapsed_s: float
) -> None:
    _write_message(
        {
            "type": "IDLE",
            "job_id": job_id,
            "payload": {
                "status": status,
                "solution_count": solution_count,
                "elapsed_s": elapsed_s,
            },
        }
    )


def _parse_int(value: Any, *, default: int, min_value: int = 0) -> int:
    try:
        if isinstance(value, bool):
            raise ValueError
        parsed = int(value)
    except Exception:
        return default
    return max(min_value, parsed)


def _build_problem_for_streaming(request: Dict[str, Any]) -> SSTProblem:
    from sst.api.basic_mode_service import (
        _default_drop_off_config,
        _drop_off_config_from_rule,
        _drop_off_rule_from_config,
        _parse_locks,
        _parse_drop_off_config,
        _parse_panels,
        _parse_rules,
        _panel_targets,
        _validate_balance,
        _validate_no_near_midplane_drop,
        _validate_no_surface_drop,
        _validate_orientation_percentages,
        _validate_panel_order,
        _validate_surface_plies,
        _validate_symmetry,
        ValidationIssue,
    )
    from sst.rules.dropoff_strategy import DropOffStrategyRule
    from sst.rules.balance import BalanceRule
    from sst.rules.orientation_percentage import OrientationPercentageRule
    from sst.rules.symmetry import SymmetryRule

    errors: List[ValidationIssue] = []
    warnings: List[ValidationIssue] = []
    solve_cfg = request.get("solve") if isinstance(request.get("solve"), dict) else {}
    solve_mode = str((solve_cfg.get("mode") or "")).strip().lower()
    layout_advisor_mode = solve_mode == "layout_advisor"

    panels = _parse_panels(request.get("panels"), errors)
    _validate_panel_order(panels, errors)
    r_full = max((panel.get("thickness", 0) for panel in panels), default=0)
    locks = _parse_locks(
        request.get("locks"),
        errors,
        row_count=int(r_full),
        panel_count=len(panels),
    )
    rules = _parse_rules(request.get("rules", []), errors, warnings, r_full=r_full)
    try:
        drop_off_cfg = _parse_drop_off_config(
            request.get("drop_off"), errors, warnings, r_full=r_full
        )
    except ValueError:
        drop_off_cfg = _default_drop_off_config()

    explicit_drop_off = "drop_off" in request
    existing_drop_rule = next(
        (rule for rule in rules if isinstance(rule, DropOffStrategyRule)), None
    )
    if explicit_drop_off:
        rules = [rule for rule in rules if not isinstance(rule, DropOffStrategyRule)]
        drop_rule = _drop_off_rule_from_config(drop_off_cfg)
        if drop_rule is not None:
            rules.append(drop_rule)
    else:
        if existing_drop_rule is not None:
            drop_off_cfg = _drop_off_config_from_rule(existing_drop_rule)
        else:
            drop_rule = _drop_off_rule_from_config(drop_off_cfg)
            if drop_rule is not None:
                rules.append(drop_rule)

    counts_semantics = request.get("counts_semantics")
    if (
        not layout_advisor_mode
        and counts_semantics is not None
        and str(counts_semantics).upper() != "EXACT"
    ):
        errors.append(
            ValidationIssue(
                code="COUNTS_SEMANTICS_UNSUPPORTED",
                message="Basic Mode only supports EXACT counts semantics.",
                field_path="counts_semantics",
            )
        )

    symmetry_hard = any(
        isinstance(rule, SymmetryRule)
        and rule.config.enabled
        and rule.config.mode.upper() == "HARD"
        for rule in rules
    )
    if symmetry_hard:
        _validate_symmetry(panels, errors)
    orientation_params = None
    for rule in rules:
        if isinstance(rule, OrientationPercentageRule) and rule.config.enabled:
            orientation_params = rule.config.params
            break
    _validate_surface_plies(panels, rules, errors)
    _validate_no_surface_drop(panels, rules, errors)
    _validate_no_near_midplane_drop(panels, rules, errors)
    if not layout_advisor_mode:
        _validate_balance(panels, warnings)
        _validate_orientation_percentages(panels, warnings, orientation_params)
        rules = [
            rule
            for rule in rules
            if not isinstance(rule, (BalanceRule, OrientationPercentageRule))
        ]

    targets = _panel_targets(panels)
    T = [panel["thickness"] for panel in panels]
    if not layout_advisor_mode:
        extra_errors = InputValidator.validate_feasibility(
            T=T,
            locks=locks,
            targets=targets,
            rules=rules,
            counts_semantics=CountsSemantics.EXACT,
        )
        for message in extra_errors:
            errors.append(
                ValidationIssue(
                    code="CONSTRAINT_INFEASIBLE",
                    message=message,
                )
            )

    if errors:
        raise ValueError("; ".join(issue.message for issue in errors))

    seed = _parse_int(solve_cfg.get("random_seed"), default=1, min_value=0)
    workers = _parse_int(solve_cfg.get("num_search_workers"), default=8, min_value=1)
    deterministic = bool(solve_cfg.get("deterministic", False))
    if deterministic:
        workers = 1

    return SSTProblem(
        T=T,
        locks=locks,
        targets=targets,
        rules=rules,
        counts_semantics=CountsSemantics.EXACT,
        num_search_workers=workers,
        random_seed=seed,
    )


class _StreamingCallback(cp_model.CpSolverSolutionCallback):
    def __init__(
        self,
        *,
        job_id: str,
        seed: int,
        vars: Dict[str, Any],
        data: Dict[str, Any],
        penalty_map: Dict[str, Any],
        has_objective: bool,
        report_improvements_only: bool,
        stop_event: threading.Event,
        start_time: float,
        run_start_monotonic: float,
    ) -> None:
        super().__init__()
        self._job_id = job_id
        self._seed = seed
        self._vars = vars
        self._data = data
        self._penalty_map = penalty_map or {}
        self._has_objective = bool(has_objective)
        self._report_improvements_only = bool(report_improvements_only)
        self._stop_event = stop_event
        self._start_time = start_time
        self._run_start_monotonic = float(run_start_monotonic)
        self._solution_idx = 0
        self._best_obj: Optional[int] = None

    @property
    def solution_count(self) -> int:
        return int(self._solution_idx)

    def OnSolutionCallback(self) -> None:
        if self._stop_event.is_set():
            self.StopSearch()
            return

        rule_report: Dict[str, Any] = {}
        total_penalty = 0
        for name, penalties in self._penalty_map.items():
            penalty_sum = 0
            count_sum = 0
            for var, weight in penalties:
                val = int(self.Value(var))
                penalty_sum += val * int(weight)
                count_sum += val
            rule_report[str(name)] = {"penalty": penalty_sum, "count": count_sum}
            total_penalty += penalty_sum

        obj = int(self.ObjectiveValue()) if self._has_objective else int(total_penalty)
        if self._report_improvements_only and self._has_objective:
            if self._best_obj is not None and obj >= self._best_obj:
                return
            self._best_obj = obj

        grid = self._extract_grid()
        no_good = self._extract_no_good()
        self._solution_idx += 1

        found_elapsed_ms = int((time.monotonic() - self._run_start_monotonic) * 1000)

        if self._stop_event.is_set():
            self.StopSearch()
            return

        _send_solution(
            self._job_id,
            self._solution_idx,
            {
                "status": "FEASIBLE",
                "objective_value": obj,
                "grid": grid,
                "no_good": no_good,
                "rule_report": rule_report,
                "metrics": {},
                "seed": self._seed,
                "time_s": time.perf_counter() - self._start_time,
                "found_elapsed_ms": found_elapsed_ms,
            },
        )

    def _extract_grid(self) -> List[List[str]]:
        angle = self._vars["angle"]
        active = self._vars["active"]
        R_full = self._data["R_full"]
        row_map = self._data["row_map_full_to_model"]
        P = self._data["P"]
        grid = []
        for r in range(R_full):
            r_model = row_map[r]
            angle_idx = int(self.Value(angle[r_model]))
            angle_str = ANGLE_STRINGS[angle_idx]
            row = []
            for p in range(P):
                if self.Value(active[r_model][p]) == 0:
                    row.append("DROP")
                else:
                    row.append(angle_str)
            grid.append(row)
        return grid

    def _extract_no_good(self) -> Dict[str, Any]:
        """Return a minimal assignment for banning exact UI-grid repeats.

        Representation is in model-row space (R_model):
          - angle[r] is an int index when any panel is active on that row, else None
          - active[r][p] are 0/1 ints for each panel
        """
        angle = self._vars["angle"]
        active = self._vars["active"]
        R_model = int(self._data.get("R", len(angle)) or 0)
        P = int(self._data.get("P", 0) or 0)
        angles: List[Optional[int]] = []
        active_rows: List[List[int]] = []

        for r in range(R_model):
            row: List[int] = []
            any_active = False
            for p in range(P):
                val = int(self.Value(active[r][p]))
                row.append(val)
                if val == 1:
                    any_active = True
            active_rows.append(row)
            if any_active:
                angles.append(int(self.Value(angle[r])))
            else:
                angles.append(None)
        return {"angle": angles, "active": active_rows}


class _JobRunner:
    def __init__(self, *, job_id: str, request: Dict[str, Any]) -> None:
        self.job_id = job_id
        self.request = request
        self.stop_event = threading.Event()
        self._solver: Optional[cp_model.CpSolver] = None
        self._thread = threading.Thread(target=self._run)

    def start(self) -> None:
        self._thread.start()

    def join(self, timeout: Optional[float] = None) -> None:
        self._thread.join(timeout=timeout)

    def is_alive(self) -> bool:
        return self._thread.is_alive()

    def request_stop(self) -> None:
        self.stop_event.set()
        solver = self._solver
        if solver is not None:
            try:
                solver.StopSearch()
            except Exception:
                pass

    def _set_solver(self, solver: cp_model.CpSolver) -> None:
        self._solver = solver

    def _run(self) -> None:
        start_time = time.monotonic()
        solve_cfg = self.request.get("solve") or {}
        mode = str((solve_cfg.get("mode") or "")).strip().lower()

        try:
            if mode in {
                "test",
                "live",
                "live_diversified",
                "live_smart",
                "layout_advisor",
            }:
                # OR-Tools CP-SAT enumerate_all_solutions requires num_search_workers=1.
                if mode == "test" and isinstance(solve_cfg, dict):
                    requested_workers = solve_cfg.get("num_search_workers")
                    requested_int = _parse_int(
                        requested_workers, default=1, min_value=1
                    )
                    if requested_int != 1:
                        solve_cfg["num_search_workers_requested"] = requested_int
                        solve_cfg["num_search_workers"] = 1
                problem = _build_problem_for_streaming(self.request)
                seed = int(problem.random_seed)
                report_improvements_only = mode in {
                    "live",
                    "live_diversified",
                    "live_smart",
                }
                enable_objective = mode in {
                    "live",
                    "live_diversified",
                    "live_smart",
                    "layout_advisor",
                }
                layout_advisor_mode = mode == "layout_advisor"
                enumerate_all = mode == "test"
                perf_start = time.perf_counter()
                callback_holder: Dict[str, _StreamingCallback] = {}
                bans = solve_cfg.get("bans") if isinstance(solve_cfg, dict) else None
                bans_list = bans if isinstance(bans, list) else None
                if mode not in {"live_diversified", "live_smart"}:
                    bans_list = None

                def callback_factory(vars, data, objective_terms, stage_name, **kwargs):
                    callback = _StreamingCallback(
                        job_id=self.job_id,
                        seed=seed,
                        vars=vars,
                        data=data,
                        penalty_map=kwargs.get("penalty_map") or {},
                        has_objective=bool(kwargs.get("has_objective", False)),
                        report_improvements_only=report_improvements_only,
                        stop_event=self.stop_event,
                        start_time=perf_start,
                        run_start_monotonic=start_time,
                    )
                    callback_holder["cb"] = callback
                    return callback

                sol = problem.solve(
                    stage="polish",
                    explain_infeasibility=False,
                    collect_stats=False,
                    use_lns=False,
                    time_limit_s=None,
                    solution_callback_factory=callback_factory,
                    enable_objective=enable_objective,
                    enumerate_all_solutions=enumerate_all,
                    on_solver_created=self._set_solver,
                    bans=bans_list,
                    validate_inputs=not layout_advisor_mode,
                    enforce_target_counts=not layout_advisor_mode,
                    count_deviation_targets=problem.targets
                    if layout_advisor_mode
                    else None,
                )
                elapsed = time.monotonic() - start_time
                final_status = "STOPPED" if self.stop_event.is_set() else sol.status
                solution_count = None
                callback = callback_holder.get("cb")
                if callback is not None:
                    solution_count = callback.solution_count

                # Streaming modes contract: do not emit DONE unless stop is requested.
                # If the underlying CP-SAT solve ends naturally, keep the job alive
                # and wait for Stop/Next while reporting an IDLE state.
                if not self.stop_event.is_set():
                    _send_idle(
                        self.job_id,
                        status=str(final_status),
                        solution_count=solution_count,
                        elapsed_s=elapsed,
                    )
                    # Wait until the UI requests Stop/Next.
                    while not self.stop_event.wait(timeout=0.2):
                        pass
                    elapsed = time.monotonic() - start_time
                    final_status = "STOPPED"

                _write_message(
                    {
                        "type": "DONE",
                        "job_id": self.job_id,
                        "payload": {
                            "status": final_status,
                            "solution_count": solution_count,
                            "elapsed_s": elapsed,
                        },
                    }
                )
                return

            # Legacy modes (single_best/timed/n_best)
            _send_progress(self.job_id, "starting", "Validating input...", 0.0)
            response = solve_basic_mode(self.request)
            elapsed = time.monotonic() - start_time
            data = response.to_dict()
            solutions = data.get("solutions", [])
            status = data.get("status", "UNKNOWN")
            _send_progress(
                self.job_id, "completed", f"Solve completed: {status}", elapsed
            )
            for rank, sol in enumerate(solutions, start=1):
                if self.stop_event.is_set():
                    break
                _send_solution(self.job_id, rank, sol)
            final_status = "STOPPED" if self.stop_event.is_set() else status
            _write_message(
                {
                    "type": "DONE",
                    "job_id": self.job_id,
                    "payload": {
                        "status": final_status,
                        "solution_count": len(solutions),
                        "elapsed_s": elapsed,
                    },
                }
            )
        except Exception as exc:
            _write_message(
                {
                    "type": "ERROR",
                    "job_id": self.job_id,
                    "error_code": "SOLVE_ERROR",
                    "message": str(exc),
                }
            )
        finally:
            with _job_lock:
                global _active_job
                if _active_job is self:
                    _active_job = None


def _handle_job(job_id: str, payload: Dict[str, Any]) -> None:
    global _active_job
    with _job_lock:
        if _active_job is not None:
            _write_message(
                {
                    "type": "ERROR",
                    "job_id": job_id,
                    "error_code": "WORKER_BUSY",
                    "message": "Worker is already running a job.",
                }
            )
            return
        runner = _JobRunner(job_id=job_id, request=payload)
        _active_job = runner

    _write_message({"type": "ACK", "job_id": job_id})
    runner.start()


def _handle_stop(job_id: str) -> None:
    with _job_lock:
        runner = _active_job
    if runner is None or runner.job_id != job_id:
        return
    runner.request_stop()
    _write_message({"type": "ACK", "job_id": job_id})


def _process_message(message: Dict[str, Any]) -> None:
    if not isinstance(message, dict):
        raise ValueError("Message must be a JSON object.")
    msg_type = message.get("type")
    job_id = str(message.get("job_id", ""))
    if msg_type == "JOB":
        payload = message.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("JOB payload must be a JSON object.")
        _handle_job(job_id, payload)
        return
    if msg_type == "STOP":
        _handle_stop(job_id)
        return
    raise ValueError(f"Unsupported message type: {msg_type!r}")


def main() -> int:
    """Main entry point for the worker process."""
    job_id: Optional[str] = None

    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue

        try:
            message = json.loads(raw)
            job_id = str(message.get("job_id", ""))
            _process_message(message)
        except json.JSONDecodeError as exc:
            _write_message(
                {
                    "type": "ERROR",
                    "job_id": job_id or "",
                    "error_code": "JSON_PARSE_ERROR",
                    "message": str(exc),
                }
            )
            return 1
        except Exception as exc:
            _write_message(
                {
                    "type": "ERROR",
                    "job_id": job_id or "",
                    "error_code": "INTERNAL_ERROR",
                    "message": str(exc),
                }
            )
            return 1

    # If stdin closes while a job is running (e.g. tests piping a single JOB),
    # wait for completion to avoid dropping output mid-run.
    with _job_lock:
        runner = _active_job
    if runner is not None:
        runner.join(timeout=30.0)
        if runner.is_alive():
            runner.request_stop()
            runner.join(timeout=5.0)
            if runner.is_alive():
                return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
