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
    }
    return {
        "signature": str(signature),
        "soft_penalty_total": int(penalty),
        "solution_id": int(solution_id),
        "run_id": int(run_id),
        "seed": int(seed),
        "mode": "LIVE",
        "status": "FEASIBLE",
        "found_elapsed_ms": 1234,
        "payload": payload,
        "soft_breakdown": {"RuleA": int(penalty)},
    }


class _FakeAuditReport:
    def to_dict(self) -> Dict[str, Any]:
        return {"rule_evaluations": [], "validations": []}


class _FakeAuditDelta:
    def __init__(self, note: str) -> None:
        self.current_report = _FakeAuditReport()
        self.change_notes = [note]


@pytest.mark.smoke
def test_results_panel_exports_replaced_solver_entries_and_manual_variants(
    qapp, monkeypatch, tmp_path: Path
):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: None, raising=True
    )
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args, **kwargs: None, raising=True
    )

    panel.reset_session()
    panel.on_live_run_started(run_id=10, seed=129)
    entry = _make_entry(
        run_id=10,
        seed=129,
        signature="sig-original",
        penalty=6,
        solution_id=1,
        grid=[["0"], ["90"]],
    )
    panel.update_live_leaderboard(run_id=10, entries=[entry])
    QTest.qWait(10)

    replaced_grid = [["90"], ["0"]]
    replaced_signature = panel._apply_manual_replace(
        source_entry=entry,
        grid=replaced_grid,
        panel_names=["P1"],
        materials={},
        audit_delta=_FakeAuditDelta("Swapped the two plies."),
    )
    assert replaced_signature

    panel._run_selector_combo.setCurrentIndex(1)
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

    exported_solver = json.loads(
        (out_run / "solution_1_1.json").read_text(encoding="utf-8")
    )
    assert exported_solver["entry"]["payload"]["grid"] == replaced_grid
    assert exported_solver["entry"]["manual_edit"]["save_mode"] == "replace"
    assert exported_solver["entry"]["manual_edit"]["change_notes"] == [
        "Swapped the two plies."
    ]

    variant_entry = panel._build_manual_variant_entry(
        source_entry=panel._runs[10].topn_entries[0],
        grid=[["0"], ["0"]],
        panel_names=["P1"],
        materials={},
        audit_delta=_FakeAuditDelta("Saved as a manual variant."),
    )
    panel._manual_variants.insert(0, variant_entry)
    panel._ensure_variants_selector_entry()
    variants_index = panel._variants_selector_index()
    assert variants_index >= 0
    panel._run_selector_combo.setCurrentIndex(variants_index)
    QTest.qWait(10)

    out_variants = tmp_path / "variants_export"
    out_variants.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        lambda *args, **kwargs: str(out_variants),
        raising=True,
    )
    panel._on_save_run()

    run_summary = json.loads(
        (out_variants / "run_summary.json").read_text(encoding="utf-8")
    )
    variants_summary = json.loads(
        (out_variants / "variants_summary.json").read_text(encoding="utf-8")
    )
    exported_variant = json.loads(
        (out_variants / "variant_1_V1.json").read_text(encoding="utf-8")
    )

    assert run_summary["collection_kind"] == "manual_variants"
    assert run_summary["variant_count"] == 1
    assert variants_summary["selector"] == "variants"
    assert exported_variant["entry_kind"] == "manual_variant"
    assert exported_variant["entry"]["soft_penalty_total"] is None
    assert exported_variant["entry"]["manual_edit"]["save_mode"] == "variant"
    assert exported_variant["entry"]["payload"]["grid"] == [["0"], ["0"]]

    out_session = tmp_path / "session_out"
    out_session.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        lambda *args, **kwargs: str(out_session),
        raising=True,
    )
    panel._on_save_session()

    session_root = out_session / "session_export"
    session_summary = json.loads(
        (session_root / "session_summary.json").read_text(encoding="utf-8")
    )
    assert (session_root / "runs" / "10" / "run_summary.json").exists()
    assert (session_root / "manual_variants" / "variants_summary.json").exists()
    assert (session_root / "manual_variants" / "variant_1_V1.json").exists()
    assert session_summary["manual_variants"]["count"] == 1
