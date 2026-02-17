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


__all__ = [
    "CellRef",
    "DetailedEvaluationReport",
    "RuleEvaluation",
    "RuleFinding",
]
