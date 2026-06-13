from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _make_entry(
    *,
    run_id: int,
    seed: int,
    signature: str,
    penalty: int,
    solution_id: int,
    found_elapsed_ms: int,
    grid: List[List[str]],
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "run_id": int(run_id),
        "seed": int(seed),
        "mode": "LIVE",
        "solution_id": int(solution_id),
        "panel_names": [f"P{i + 1}" for i in range(len(grid[0]))],
        "symmetry_line": False,
        "grid": grid,
        "rule_report": {"RuleA": {"penalty": int(penalty), "count": 1}},
        "metrics": {"dummy": 1},
        "found_elapsed_ms": int(found_elapsed_ms),
    }
    return {
        "signature": str(signature),
        "soft_penalty_total": int(penalty),
        "solution_id": int(solution_id),
        "run_id": int(run_id),
        "seed": int(seed),
        "mode": "LIVE",
        "status": "OPTIMAL" if int(penalty) == 0 else "FEASIBLE",
        "found_elapsed_ms": int(found_elapsed_ms),
        "payload": payload,
        "soft_breakdown": {"RuleA": int(penalty)},
    }


@pytest.mark.smoke
def test_results_panel_live_history_preserved_and_history_view_freezes_table(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    panel.reset_session()
    panel.on_live_run_started(run_id=100, seed=1)

    run1_entry = _make_entry(
        run_id=100,
        seed=1,
        signature="sig-run1",
        penalty=10,
        solution_id=1,
        found_elapsed_ms=1234,
        grid=[["0"]],
    )
    panel.update_live_leaderboard(run_id=100, entries=[run1_entry])
    QTest.qWait(10)
    assert panel._leaderboard_table.rowCount() == 1
    assert panel._leaderboard_table.item(0, 2).text() == "1.234"

    panel.archive_run(run_id=100, seed=1)
    assert panel._run_selector_combo.count() == 2

    panel.on_live_run_started(run_id=101, seed=2)
    assert panel._leaderboard_table.rowCount() == 0

    run2_entry = _make_entry(
        run_id=101,
        seed=2,
        signature="sig-run2",
        penalty=5,
        solution_id=1,
        found_elapsed_ms=2000,
        grid=[["90"]],
    )
    panel.update_live_leaderboard(run_id=101, entries=[run2_entry])
    QTest.qWait(10)
    assert panel._leaderboard_table.rowCount() == 1
    assert panel._leaderboard_entries[0]["signature"] == "sig-run2"

    # Switch to archived run and ensure the live run no longer overwrites the table.
    idx = panel._index_for_run_id(100)
    assert idx > 0
    panel._run_selector_combo.setCurrentIndex(idx)
    QTest.qWait(10)
    assert panel._leaderboard_entries[0]["signature"] == "sig-run1"
    assert panel._history_indicator_label.isVisible()
    assert panel._go_live_button.isEnabled()

    run2_entry_updated = _make_entry(
        run_id=101,
        seed=2,
        signature="sig-run2-updated",
        penalty=3,
        solution_id=2,
        found_elapsed_ms=2500,
        grid=[["+45"]],
    )
    panel.update_live_leaderboard(run_id=101, entries=[run2_entry_updated])
    QTest.qWait(10)
    assert panel._leaderboard_entries[0]["signature"] == "sig-run1"

    panel._go_live_button.click()
    QTest.qWait(10)
    assert panel._leaderboard_entries[0]["signature"] == "sig-run2-updated"
    assert not panel._history_indicator_label.isVisible()


@pytest.mark.smoke
def test_main_window_stop_then_start_resets_live_session_history(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    class _FakeWorkerClient:
        def __init__(self) -> None:
            self.starts: List[Dict[str, Any]] = []
            self.stops: List[str] = []
            self.last_job_id: str | None = None
            self.last_request: Dict[str, Any] | None = None

        def start(self, *, job_id: str, request: Dict[str, Any]) -> None:
            self.last_job_id = str(job_id)
            self.last_request = dict(request)
            self.starts.append(
                {"job_id": self.last_job_id, "request": self.last_request}
            )

        def stop(self, *, job_id: str) -> None:
            self.stops.append(str(job_id))

    worker = _FakeWorkerClient()
    window = MainWindow(worker_client=worker)
    monkeypatch.setattr(
        window._basic_mode_panel,
        "validate",
        lambda: {"valid": True, "errors": []},
        raising=False,
    )

    def _build_request() -> Dict[str, Any]:
        window._artifacts_dir = None
        return {
            "panels": [],
            "rules": [],
            "drop_off": {},
            "solve": {
                "mode": "live",
                "top_n": 3,
                "random_seed": 1,
                "auto_next_time_sec": 0,
                "auto_next_penalty_threshold": 0,
            },
            "artifacts": {},
        }

    monkeypatch.setattr(window, "_build_request", _build_request, raising=False)

    window.show()
    QTest.qWait(10)

    window._solve_mode_panel._live_radio.click()
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)

    job1 = worker.last_job_id
    assert job1

    window._run_controller.on_worker_message(
        {
            "type": "SOLUTION",
            "job_id": job1,
            "payload": {
                "grid": [["0"]],
                "rule_report": {"R": {"penalty": 1, "count": 1}},
            },
        }
    )
    QTest.qWait(10)
    assert window._results_panel._leaderboard_table.rowCount() == 1

    # Next archives run1 and starts run2.
    window._solve_mode_panel._next_button.click()
    QTest.qWait(10)
    window._run_controller.on_worker_message(
        {"type": "DONE", "job_id": job1, "payload": {"status": "STOPPED"}}
    )
    QTest.qWait(10)
    job2 = worker.last_job_id
    assert job2 and job2 != job1
    assert window._results_panel._run_selector_combo.count() == 2

    # Stop should not clear history immediately.
    window._solve_mode_panel._stop_button.click()
    QTest.qWait(10)
    window._run_controller.on_worker_message(
        {"type": "DONE", "job_id": job2, "payload": {"status": "STOPPED"}}
    )
    QTest.qWait(10)
    assert window._results_panel._run_selector_combo.count() == 2

    # Start again should reset session history (Stop → Start).
    window._solve_mode_panel._start_button.click()
    QTest.qWait(10)
    assert worker.last_job_id is not None and worker.last_job_id != job2
    assert window._results_panel._run_selector_combo.count() == 1

    window.close()


@pytest.mark.smoke
def test_results_panel_save_run_and_session_exports(qapp, monkeypatch, tmp_path: Path):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    # Create a session with two runs (one archived, one live).
    panel.reset_session()
    panel.on_live_run_started(run_id=10, seed=129)
    run1_entries = [
        _make_entry(
            run_id=10,
            seed=129,
            signature="s1",
            penalty=10,
            solution_id=1,
            found_elapsed_ms=111,
            grid=[["0"]],
        ),
        _make_entry(
            run_id=10,
            seed=129,
            signature="s2",
            penalty=5,
            solution_id=2,
            found_elapsed_ms=222,
            grid=[["90"]],
        ),
    ]
    panel.update_live_leaderboard(run_id=10, entries=run1_entries)
    panel.archive_run(run_id=10, seed=129)

    panel.on_live_run_started(run_id=11, seed=130)
    run2_entries = [
        _make_entry(
            run_id=11,
            seed=130,
            signature="s3",
            penalty=7,
            solution_id=1,
            found_elapsed_ms=333,
            grid=[["+45"]],
        )
    ]
    panel.update_live_leaderboard(run_id=11, entries=run2_entries)

    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: None, raising=True
    )
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args, **kwargs: None, raising=True
    )

    # Save Run… should export the currently selected run (switch to archived run first).
    idx = panel._index_for_run_id(10)
    assert idx > 0
    panel._run_selector_combo.setCurrentIndex(idx)
    QTest.qWait(10)

    out_run = tmp_path / "run_export"
    out_run.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        lambda *args, **kwargs: str(out_run),
        raising=True,
    )
    panel._on_save_run()
    assert (out_run / "run_summary.json").exists()
    run_summary = json.loads((out_run / "run_summary.json").read_text(encoding="utf-8"))
    assert run_summary["run_id"] == 10
    assert len(run_summary["topn"]) == 2
    assert (out_run / "solution_1_1.json").exists()
    assert (out_run / "solution_1_1.png").exists()
    exported_solution = json.loads(
        (out_run / "solution_1_1.json").read_text(encoding="utf-8")
    )
    assert "rule_report" in exported_solution["entry"]["payload"]
    assert "metrics" in exported_solution["entry"]["payload"]

    # Save Session… should export archived + current live snapshot.
    out_session = tmp_path / "session_out"
    out_session.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        lambda *args, **kwargs: str(out_session),
        raising=True,
    )
    panel._on_save_session()
    root = out_session / "session_export"
    assert (root / "session_summary.json").exists()
    assert (root / "runs" / "10" / "run_summary.json").exists()
    assert (root / "runs" / "10" / "solutions" / "solution_1_1.json").exists()
    assert (root / "runs" / "11" / "run_summary.json").exists()
    assert (root / "runs" / "11" / "solutions" / "solution_1_1.json").exists()
