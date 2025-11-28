"""
Base classes for the Rule Engine.

All rules inherit from the abstract Rule class and produce RuleViolation objects.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, TYPE_CHECKING, Tuple
from enum import Enum, auto

from ..constants import RulePriority

if TYPE_CHECKING:
    from ..models.laminate import Laminate
    from ..models.sst import SST


class ViolationSeverity(Enum):
    """How severe is the violation."""

    NONE = auto()  # No violation
    MINOR = auto()  # Small deviation
    MODERATE = auto()  # Significant deviation
    SEVERE = auto()  # Major violation
    CRITICAL = auto()  # Must be fixed


@dataclass
class RuleViolation:
    """
    Detailed information about a rule violation.
    
    Attributes:
        rule_name: Name of the violated rule
        rule_id: Unique identifier for the rule
        priority: Rule priority level
        severity: How severe is this violation
        penalty: Calculated penalty value
        positions: Ply indices where violation occurs
        panels: Panel indices involved (for SST rules)
        message: Human-readable description
        details: Additional violation details
        can_repair: Whether automatic repair is possible
    """

    rule_name: str
    rule_id: str
    priority: RulePriority
    severity: ViolationSeverity
    penalty: float
    positions: List[int] = field(default_factory=list)
    panels: List[int] = field(default_factory=list)
    message: str = ""
    details: dict = field(default_factory=dict)
    can_repair: bool = True

    @property
    def is_hard_constraint(self) -> bool:
        """Check if this is a hard constraint violation."""
        return self.priority <= RulePriority.HARD_STRUCTURAL

    @property
    def is_critical(self) -> bool:
        """Check if violation is critical (must fix)."""
        return self.severity == ViolationSeverity.CRITICAL or self.is_hard_constraint


@dataclass
class RuleResult:
    """
    Complete result of checking a rule.
    
    Attributes:
        rule_name: Name of the rule
        passed: Whether the rule is satisfied
        violations: List of violations (empty if passed)
        score: Rule-specific score (higher = better)
        checked_items: Number of items checked
    """

    rule_name: str
    passed: bool
    violations: List[RuleViolation] = field(default_factory=list)
    score: float = 1.0  # 1.0 = perfect, 0.0 = worst
    checked_items: int = 0

    @property
    def total_penalty(self) -> float:
        """Sum of all violation penalties."""
        return sum(v.penalty for v in self.violations)

    @property
    def violation_count(self) -> int:
        """Number of violations."""
        return len(self.violations)


class Rule(ABC):
    """
    Abstract base class for all design rules.
    
    Each rule must implement:
    - check_laminate(): Evaluate a single laminate
    - check_sst(): Evaluate complete SST (optional override)
    
    Rules are characterized by:
    - name: Human-readable name
    - rule_id: Unique identifier
    - priority: RulePriority level
    - weight: Penalty weight for violations
    - enabled: Whether rule is active
    """

    def __init__(
        self,
        name: str,
        rule_id: str,
        priority: RulePriority,
        weight: float,
        enabled: bool = True,
    ):
        self.name = name
        self.rule_id = rule_id
        self.priority = priority
        self.weight = weight
        self.enabled = enabled

    @abstractmethod
    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Check rule against a single laminate.
        
        Args:
            laminate: The laminate to check
            
        Returns:
            RuleResult with pass/fail status and violations
        """
        raise NotImplementedError

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check rule against complete SST.
        
        Default implementation checks each panel's laminate.
        Override for SST-specific rules (e.g., continuity, ply drops).
        
        Args:
            sst: The SST to check
            
        Returns:
            RuleResult with pass/fail status and violations
        """
        all_violations: List[RuleViolation] = []
        total_checked = 0

        # Check each panel's laminate
        laminates = sst.get_all_laminates()
        for panel_idx, laminate in laminates.items():
            result = self.check_laminate(laminate)

            # Add panel index to violations
            for violation in result.violations:
                violation.panels.append(panel_idx)
                all_violations.append(violation)

            total_checked += result.checked_items

        passed = len(all_violations) == 0
        score = 1.0 - (len(all_violations) / max(1, total_checked))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=all_violations,
            score=max(0.0, score),
            checked_items=total_checked,
        )

    def calculate_penalty(self, violation_count: int, violation_magnitude: float = 1.0) -> float:
        """
        Calculate penalty for violations.
        
        Args:
            violation_count: Number of violations
            violation_magnitude: Severity multiplier (0-1)
            
        Returns:
            Penalty value
        """
        if self.priority <= RulePriority.HARD_STRUCTURAL:
            # Hard constraint - very high penalty
            return self.weight * violation_count * 1000
        else:
            # Soft constraint - graduated penalty
            return self.weight * violation_count * violation_magnitude

    def create_violation(
        self,
        message: str,
        positions: Optional[List[int]] = None,
        panels: Optional[List[int]] = None,
        severity: ViolationSeverity = ViolationSeverity.MODERATE,
        details: Optional[dict] = None,
        can_repair: bool = True,
    ) -> RuleViolation:
        """
        Helper to create a violation with this rule's properties.
        """
        violation_count = len(positions) if positions else 1
        penalty = self.calculate_penalty(violation_count)

        return RuleViolation(
            rule_name=self.name,
            rule_id=self.rule_id,
            priority=self.priority,
            severity=severity,
            penalty=penalty,
            positions=positions or [],
            panels=panels or [],
            message=message,
            details=details or {},
            can_repair=can_repair,
        )

    def __repr__(self) -> str:
        status = "ON" if self.enabled else "OFF"
        return f"{self.__class__.__name__}({self.name}, priority={self.priority.name}, {status})"


class LaminateRule(Rule):
    """Base class for rules that only check individual laminates."""

    def check_sst(self, sst: SST) -> RuleResult:
        """Check each panel laminate independently."""
        return super().check_sst(sst)


class SSTRule(Rule):
    """Base class for rules that check SST-level constraints (ply drops, transitions)."""

    @abstractmethod
    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check SST-specific constraints.
        
        Must be implemented by subclasses.
        """
        raise NotImplementedError

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        SST rules don't apply to single laminates.
        
        Returns passing result by default.
        """
        return RuleResult(
            rule_name=self.name,
            passed=True,
            violations=[],
            score=1.0,
            checked_items=0,
        )
