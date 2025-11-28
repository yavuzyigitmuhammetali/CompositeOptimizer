"""
SST validation utilities.

Comprehensive validation of SST for all constraints.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, TYPE_CHECKING

from ..constants import RulePriority

if TYPE_CHECKING:
    from ..models.panel import PanelSet
    from ..models.sst import SST
    from ..rules.rule_engine import EvaluationResult, RuleEngine


@dataclass
class ValidationIssue:
    """Single validation issue."""

    category: str
    severity: str  # "error", "warning", "info"
    message: str
    ply_index: Optional[int] = None
    panel_index: Optional[int] = None
    rule_id: Optional[str] = None


@dataclass
class SSTValidationResult:
    """Complete SST validation result."""

    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    panel_results: Dict[int, "EvaluationResult"] = field(default_factory=dict)
    sst_score: float = 0.0

    @property
    def error_count(self) -> int:
        """Count errors."""
        return sum(1 for i in self.issues if i.severity == "error")

    @property
    def warning_count(self) -> int:
        """Count warnings."""
        return sum(1 for i in self.issues if i.severity == "warning")

    def get_errors(self) -> List[ValidationIssue]:
        """Get error issues."""
        return [i for i in self.issues if i.severity == "error"]

    def get_warnings(self) -> List[ValidationIssue]:
        """Get warning issues."""
        return [i for i in self.issues if i.severity == "warning"]


class SSTValidator:
    """
    Comprehensive SST validator.
    
    Validates:
    1. Structural rules (per panel)
    2. SST-level rules (across panels)
    3. Blending constraints
    4. User constraints
    """

    def __init__(self, rule_engine: Optional["RuleEngine"] = None):
        self.rule_engine = rule_engine

    def validate(self, sst: "SST") -> SSTValidationResult:
        """Perform complete SST validation."""
        issues: List[ValidationIssue] = []
        panel_results: Dict[int, EvaluationResult] = {}

        structure_issues = self._validate_structure(sst)
        issues.extend(structure_issues)

        if self.rule_engine:
            for panel_idx in range(sst.cols):
                laminate = sst.get_panel_laminate(panel_idx)
                result = self.rule_engine.evaluate_laminate(laminate)
                panel_results[panel_idx] = result

                for violation in result.hard_violations + result.soft_violations + result.user_violations:
                    issues.append(
                        ValidationIssue(
                            category="rule_violation",
                            severity="error" if violation.is_hard_constraint else "warning",
                            message=f"P{panel_idx}: {violation.message}",
                            panel_index=panel_idx,
                            rule_id=violation.rule_id,
                        )
                    )

        if self.rule_engine:
            sst_result = self.rule_engine.evaluate_sst(sst)

            for violation in sst_result.hard_violations + sst_result.soft_violations + sst_result.user_violations:
                issues.append(
                    ValidationIssue(
                        category="sst_rule_violation",
                        severity="error" if violation.is_hard_constraint else "warning",
                        message=violation.message,
                        ply_index=violation.positions[0] if violation.positions else None,
                        panel_index=violation.panels[0] if violation.panels else None,
                        rule_id=violation.rule_id,
                    )
                )

        blending_issues = self._validate_blending(sst)
        issues.extend(blending_issues)

        if panel_results:
            avg_score = sum(r.score for r in panel_results.values()) / len(panel_results)
        else:
            avg_score = 1.0 if not issues else 0.0

        is_valid = all(i.severity != "error" for i in issues)

        return SSTValidationResult(is_valid=is_valid, issues=issues, panel_results=panel_results, sst_score=avg_score)

    def _validate_structure(self, sst: "SST") -> List[ValidationIssue]:
        """Validate basic SST structure."""
        issues: List[ValidationIssue] = []

        if sst.rows == 0:
            issues.append(ValidationIssue(category="structure", severity="error", message="SST has no rows"))

        if sst.cols == 0:
            issues.append(ValidationIssue(category="structure", severity="error", message="SST has no columns (panels)"))

        for panel_idx in range(sst.cols):
            column = sst.get_column(panel_idx)
            active_count = sum(1 for cell in column if cell.is_active)
            expected_count = sst.panel_set[panel_idx].ply_count

            if active_count != expected_count:
                issues.append(
                    ValidationIssue(
                        category="structure",
                        severity="error",
                        message=f"Panel {panel_idx}: {active_count} active plies, expected {expected_count}",
                        panel_index=panel_idx,
                    )
                )

        return issues

    def _validate_blending(self, sst: "SST") -> List[ValidationIssue]:
        """Validate blending constraints."""
        issues: List[ValidationIssue] = []

        for ply_idx in range(sst.rows):
            row = sst.get_row(ply_idx)

            dropped = False
            for panel_idx, cell in enumerate(row):
                if cell.is_dropped:
                    dropped = True
                elif dropped:
                    issues.append(
                        ValidationIssue(
                            category="blending",
                            severity="error",
                            message=f"Ply {ply_idx} reappears after being dropped",
                            ply_index=ply_idx,
                            panel_index=panel_idx,
                        )
                    )

            angles = set()
            for cell in row:
                if cell.is_active:
                    angles.add(cell.angle)

            if len(angles) > 1:
                issues.append(
                    ValidationIssue(
                        category="blending",
                        severity="error",
                        message=f"Ply {ply_idx} has inconsistent angles: {[a.value for a in angles]}",
                        ply_index=ply_idx,
                    )
                )

        return issues

    def quick_validate(self, sst: "SST") -> bool:
        """Quick validation - returns True/False without detailed issues."""
        for panel_idx in range(sst.cols):
            column = sst.get_column(panel_idx)
            active_count = sum(1 for cell in column if cell.is_active)
            expected_count = sst.panel_set[panel_idx].ply_count

            if active_count != expected_count:
                return False

        for ply_idx in range(sst.rows):
            row = sst.get_row(ply_idx)
            dropped = False

            for cell in row:
                if cell.is_dropped:
                    dropped = True
                elif dropped:
                    return False

        return True
