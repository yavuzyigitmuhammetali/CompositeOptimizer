"""
Rule Engine - The brain that orchestrates all rules.

Evaluates, prioritizes, and aggregates rule results.
"""
from __future__ import annotations

from typing import List, Dict, Optional, TYPE_CHECKING
from dataclasses import dataclass, field

from .base import Rule, RuleResult, RuleViolation, ViolationSeverity
from ..constants import RulePriority

# Import all rules
from .hard.symmetry import SymmetryRule
from .hard.balance import BalanceRule
from .hard.continuity import ContinuityRule
from .hard.physical import PhysicalRule
from .soft.contiguity import ContiguityRule
from .soft.disorientation import DisorientationRule
from .soft.damtol import DamageToleranceRule
from .soft.ten_percent import TenPercentRule
from .soft.covering import CoveringRule
from .soft.max_stopping import MaxStoppingRule
from .soft.delta_n import DeltaNRule
from .soft.internal_continuity import InternalContinuityRule
from .soft.staggering import StaggeringRule
from .soft.grouping import GroupingRule
from .soft.leaf_in import LeafInRule
from .user.user_locks import UserLockPositionRule, UserTargetCountRule

if TYPE_CHECKING:
    from ..models.laminate import Laminate
    from ..models.sst import SST
    from ..models.user_constraints import UserConstraints
    from ..models.optimization_config import RuleConfig


@dataclass
class EvaluationResult:
    """
    Complete evaluation result from all rules.
    """

    passed: bool  # All hard constraints satisfied
    total_penalty: float  # Sum of all penalties
    score: float  # Normalized score (0-1)
    hard_violations: List[RuleViolation]  # Hard constraint violations
    soft_violations: List[RuleViolation]  # Soft constraint violations
    user_violations: List[RuleViolation]  # User constraint violations
    rule_results: Dict[str, RuleResult]  # Per-rule results

    @property
    def violation_count(self) -> int:
        return len(self.hard_violations) + len(self.soft_violations) + len(self.user_violations)

    @property
    def is_feasible(self) -> bool:
        """Check if solution satisfies all hard constraints."""
        return len(self.hard_violations) == 0 and len(self.user_violations) == 0


class RuleEngine:
    """
    Central engine for rule evaluation.
    
    Manages all rules, evaluates laminates/SSTs, and produces
    aggregated results with proper prioritization.
    """

    def __init__(self, config: Optional["RuleConfig"] = None, user_constraints: Optional["UserConstraints"] = None):
        self.rules: List[Rule] = []
        self.config = config
        self.user_constraints = user_constraints

        self._initialize_rules()

    def _initialize_rules(self) -> None:
        """Initialize all rules based on configuration."""
        from ..models.optimization_config import RuleConfig

        config = self.config or RuleConfig()

        # Physical impossibility (always enabled)
        self.rules.append(PhysicalRule())

        # User constraints (if provided)
        if self.user_constraints:
            self.rules.append(UserLockPositionRule(self.user_constraints))

            # Add target count rules for each panel
            for panel_idx, targets in self.user_constraints.panel_targets.items():
                if any(t > 0 for t in targets.values()):
                    self.rules.append(UserTargetCountRule(panel_idx, targets))

        # Hard constraints
        self.rules.append(SymmetryRule(enabled=config.symmetry_enabled))
        self.rules.append(BalanceRule(enabled=config.balance_enabled))
        self.rules.append(ContinuityRule(enabled=config.continuity_enabled))

        # Soft constraints - High priority
        self.rules.append(
            ContiguityRule(
                max_consecutive=config.contiguity_max,
                enabled=config.contiguity_enabled,
            )
        )
        self.rules.append(
            DisorientationRule(
                max_angle_change=config.disorientation_max,
                enabled=config.disorientation_enabled,
            )
        )
        self.rules.append(
            CoveringRule(
                protected_ply_count=config.covering_plies,
                enabled=config.covering_enabled,
            )
        )

        # Soft constraints - Medium priority
        self.rules.append(DamageToleranceRule(enabled=config.damtol_enabled))
        self.rules.append(
            TenPercentRule(
                min_percentage=config.ten_percent_min,
                enabled=config.ten_percent_enabled,
            )
        )
        self.rules.append(
            MaxStoppingRule(
                max_drops=config.max_stopping_limit,
                enabled=config.max_stopping_enabled,
            )
        )
        self.rules.append(
            DeltaNRule(
                max_delta=config.delta_n_max,
                enabled=config.delta_n_enabled,
            )
        )
        self.rules.append(
            InternalContinuityRule(
                max_consecutive_drops=config.internal_continuity_interval,
                enabled=config.internal_continuity_enabled,
            )
        )

        # Soft constraints - Low priority
        self.rules.append(StaggeringRule(enabled=config.staggering_enabled))
        self.rules.append(GroupingRule(enabled=config.grouping_enabled))
        self.rules.append(LeafInRule(enabled=config.leaf_in_enabled))

        # Sort by priority
        self.rules.sort(key=lambda r: r.priority)

    def evaluate_laminate(self, laminate: "Laminate") -> EvaluationResult:
        """
        Evaluate a single laminate against all applicable rules.
        
        Args:
            laminate: The laminate to evaluate
            
        Returns:
            Complete evaluation result
        """
        rule_results: Dict[str, RuleResult] = {}
        hard_violations: List[RuleViolation] = []
        soft_violations: List[RuleViolation] = []
        user_violations: List[RuleViolation] = []
        total_penalty = 0.0

        for rule in self.rules:
            if not rule.enabled:
                continue

            # Check if rule applies to laminates
            result = rule.check_laminate(laminate)
            rule_results[rule.rule_id] = result

            total_penalty += result.total_penalty

            # Categorize violations
            for violation in result.violations:
                if violation.priority == RulePriority.USER_LOCKED:
                    user_violations.append(violation)
                elif violation.is_hard_constraint:
                    hard_violations.append(violation)
                else:
                    soft_violations.append(violation)

        # Calculate overall score
        passed = len(hard_violations) == 0 and len(user_violations) == 0

        if rule_results:
            avg_score = sum(r.score for r in rule_results.values()) / len(rule_results)
        else:
            avg_score = 1.0

        return EvaluationResult(
            passed=passed,
            total_penalty=total_penalty,
            score=avg_score,
            hard_violations=hard_violations,
            soft_violations=soft_violations,
            user_violations=user_violations,
            rule_results=rule_results,
        )

    def evaluate_sst(self, sst: "SST") -> EvaluationResult:
        """
        Evaluate complete SST against all rules.
        
        This checks both laminate-level and SST-level rules.
        
        Args:
            sst: The SST to evaluate
            
        Returns:
            Complete evaluation result
        """
        rule_results: Dict[str, RuleResult] = {}
        hard_violations: List[RuleViolation] = []
        soft_violations: List[RuleViolation] = []
        user_violations: List[RuleViolation] = []
        total_penalty = 0.0

        for rule in self.rules:
            if not rule.enabled:
                continue

            result = rule.check_sst(sst)
            rule_results[rule.rule_id] = result

            total_penalty += result.total_penalty

            for violation in result.violations:
                if violation.priority == RulePriority.USER_LOCKED:
                    user_violations.append(violation)
                elif violation.is_hard_constraint:
                    hard_violations.append(violation)
                else:
                    soft_violations.append(violation)

        passed = len(hard_violations) == 0 and len(user_violations) == 0

        if rule_results:
            avg_score = sum(r.score for r in rule_results.values()) / len(rule_results)
        else:
            avg_score = 1.0

        return EvaluationResult(
            passed=passed,
            total_penalty=total_penalty,
            score=avg_score,
            hard_violations=hard_violations,
            soft_violations=soft_violations,
            user_violations=user_violations,
            rule_results=rule_results,
        )

    def get_enabled_rules(self) -> List[Rule]:
        """Get list of enabled rules."""
        return [r for r in self.rules if r.enabled]

    def get_rule(self, rule_id: str) -> Optional[Rule]:
        """Get rule by ID."""
        for rule in self.rules:
            if rule.rule_id == rule_id:
                return rule
        return None

    def enable_rule(self, rule_id: str) -> bool:
        """Enable a rule by ID."""
        rule = self.get_rule(rule_id)
        if rule:
            rule.enabled = True
            return True
        return False

    def disable_rule(self, rule_id: str) -> bool:
        """Disable a rule by ID."""
        rule = self.get_rule(rule_id)
        if rule:
            rule.enabled = False
            return True
        return False

    def get_summary(self) -> Dict[str, object]:
        """Get summary of rule engine configuration."""
        enabled_rules = self.get_enabled_rules()

        hard_count = sum(1 for r in enabled_rules if r.priority <= RulePriority.HARD_STRUCTURAL)
        soft_count = len(enabled_rules) - hard_count

        return {
            "total_rules": len(self.rules),
            "enabled_rules": len(enabled_rules),
            "hard_constraints": hard_count,
            "soft_constraints": soft_count,
            "rule_list": [
                {
                    "id": r.rule_id,
                    "name": r.name,
                    "priority": r.priority.name,
                    "enabled": r.enabled,
                }
                for r in self.rules
            ],
        }
