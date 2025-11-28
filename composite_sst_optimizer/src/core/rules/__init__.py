"""
Rule Engine package - Complete constraint evaluation system.
"""
from __future__ import annotations

from .base import Rule, RuleResult, RuleViolation, ViolationSeverity, LaminateRule, SSTRule
from .rule_engine import RuleEngine, EvaluationResult
from .fitness import FitnessCalculator, FitnessResult

# Hard constraints
from .hard.symmetry import SymmetryRule
from .hard.balance import BalanceRule
from .hard.continuity import ContinuityRule
from .hard.physical import PhysicalRule

# Soft constraints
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

# User constraints
from .user.user_locks import UserLockPositionRule, UserTargetCountRule

__all__ = [
    # Base
    "Rule",
    "RuleResult",
    "RuleViolation",
    "ViolationSeverity",
    "LaminateRule",
    "SSTRule",
    # Engine
    "RuleEngine",
    "EvaluationResult",
    "FitnessCalculator",
    "FitnessResult",
    # Hard constraints
    "SymmetryRule",
    "BalanceRule",
    "ContinuityRule",
    "PhysicalRule",
    # Soft constraints
    "ContiguityRule",
    "DisorientationRule",
    "DamageToleranceRule",
    "TenPercentRule",
    "CoveringRule",
    "MaxStoppingRule",
    "DeltaNRule",
    "InternalContinuityRule",
    "StaggeringRule",
    "GroupingRule",
    "LeafInRule",
    # User constraints
    "UserLockPositionRule",
    "UserTargetCountRule",
]
