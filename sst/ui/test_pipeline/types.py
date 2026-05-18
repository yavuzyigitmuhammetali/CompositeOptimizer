from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class TestStepId(str, Enum):
    __test__ = False

    STATIC_CONSISTENCY = "static_consistency"
    FEASIBILITY_PROBE = "feasibility_probe"
    INFEASIBILITY_ANALYSIS = "infeasibility_analysis"
    LAYOUT_ADVISOR = "layout_advisor"
    WEIGHT_ADVISOR = "weight_advisor"


class StepStatus(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR = "ERROR"
    STOPPED = "STOPPED"


@dataclass
class TestRecommendation:
    rule_name: str
    current_weight: int
    suggested_weight: int
    reason: str
    confidence: str
    impact: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_name": str(self.rule_name),
            "current_weight": int(self.current_weight),
            "suggested_weight": int(self.suggested_weight),
            "reason": str(self.reason),
            "confidence": str(self.confidence),
            "impact": str(self.impact),
        }


@dataclass
class StepResult:
    step_id: TestStepId
    status: StepStatus
    summary: str
    messages: List[str] = field(default_factory=list)
    is_final: bool = True
    data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_id": self.step_id.value,
            "status": self.status.value,
            "summary": str(self.summary),
            "messages": [str(item) for item in self.messages],
            "is_final": bool(self.is_final),
            "data": dict(self.data or {}),
        }
