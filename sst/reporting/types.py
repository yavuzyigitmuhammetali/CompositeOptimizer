from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class CellRef:
    row: int
    panel: int

    def to_dict(self) -> Dict[str, int]:
        return {"row": int(self.row), "panel": int(self.panel)}


@dataclass
class RuleFinding:
    rule_id: str
    title: str
    severity: str
    message: str
    cells: List[CellRef] = field(default_factory=list)
    panels: List[int] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": str(self.rule_id),
            "title": str(self.title),
            "severity": str(self.severity),
            "message": str(self.message),
            "cells": [cell.to_dict() for cell in self.cells],
            "panels": [int(panel) for panel in self.panels],
            "metrics": dict(self.metrics),
        }


@dataclass
class RuleEvaluation:
    rule_id: str
    display_name: str
    score_0_100: float
    status: str
    raw_metrics: Dict[str, Any] = field(default_factory=dict)
    findings: List[RuleFinding] = field(default_factory=list)
    solver_penalty: Optional[int] = None
    solver_count: Optional[int] = None
    explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        payload = {
            "rule_id": str(self.rule_id),
            "display_name": str(self.display_name),
            "score_0_100": round(float(self.score_0_100), 2),
            "status": str(self.status),
            "raw_metrics": dict(self.raw_metrics),
            "findings": [finding.to_dict() for finding in self.findings],
            "explanation": str(self.explanation),
        }
        if self.solver_penalty is not None:
            payload["solver_penalty"] = int(self.solver_penalty)
        if self.solver_count is not None:
            payload["solver_count"] = int(self.solver_count)
        return payload


@dataclass
class RuleDelta:
    rule_id: str
    display_name: str
    before_score_0_100: float
    after_score_0_100: float
    delta_score_0_100: float
    before_status: str
    after_status: str
    before_finding_count: int
    after_finding_count: int
    trend: str
    summary: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": str(self.rule_id),
            "display_name": str(self.display_name),
            "before_score_0_100": round(float(self.before_score_0_100), 2),
            "after_score_0_100": round(float(self.after_score_0_100), 2),
            "delta_score_0_100": round(float(self.delta_score_0_100), 2),
            "before_status": str(self.before_status),
            "after_status": str(self.after_status),
            "before_finding_count": int(self.before_finding_count),
            "after_finding_count": int(self.after_finding_count),
            "trend": str(self.trend),
            "summary": str(self.summary),
        }


@dataclass
class DetailedEvaluationReport:
    metadata: Dict[str, Any]
    grid: List[List[str]]
    panel_names: List[str]
    rule_evaluations: List[RuleEvaluation]
    validations: List[RuleFinding] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    artifacts: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metadata": dict(self.metadata),
            "grid": [list(row) for row in self.grid],
            "panel_names": list(self.panel_names),
            "rule_evaluations": [entry.to_dict() for entry in self.rule_evaluations],
            "validations": [entry.to_dict() for entry in self.validations],
            "notes": list(self.notes),
            "artifacts": dict(self.artifacts),
        }


@dataclass
class EditAuditDelta:
    baseline_report: DetailedEvaluationReport
    current_report: DetailedEvaluationReport
    summary_counts: Dict[str, Any] = field(default_factory=dict)
    rule_deltas: List[RuleDelta] = field(default_factory=list)
    change_notes: List[str] = field(default_factory=list)
    highlight_cells: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "baseline_report": self.baseline_report.to_dict(),
            "current_report": self.current_report.to_dict(),
            "summary_counts": dict(self.summary_counts),
            "rule_deltas": [entry.to_dict() for entry in self.rule_deltas],
            "change_notes": list(self.change_notes),
            "highlight_cells": [dict(item) for item in self.highlight_cells],
        }


__all__ = [
    "CellRef",
    "EditAuditDelta",
    "DetailedEvaluationReport",
    "RuleDelta",
    "RuleEvaluation",
    "RuleFinding",
]
