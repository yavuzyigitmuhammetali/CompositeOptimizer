"""
Fitness Calculator - Converts rule evaluations to optimization scores.

Handles the translation from violations to fitness values for GA.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional
from dataclasses import dataclass

from .rule_engine import RuleEngine, EvaluationResult
from ..constants import RulePriority

if TYPE_CHECKING:
    from ..models.laminate import Laminate
    from ..models.sst import SST


@dataclass
class FitnessResult:
    """
    Fitness calculation result.
    """

    fitness: float  # Final fitness value (higher = better)
    is_feasible: bool  # Satisfies all hard constraints
    hard_penalty: float  # Penalty from hard constraint violations
    soft_penalty: float  # Penalty from soft constraint violations
    user_penalty: float  # Penalty from user constraint violations
    base_score: float  # Score before penalties
    evaluation: EvaluationResult  # Full evaluation details


class FitnessCalculator:
    """
    Calculates fitness values for GA optimization.
    
    Fitness Formula:
        fitness = base_score - hard_penalty - soft_penalty - user_penalty
    
    Where:
        - base_score: Base fitness (typically 1000)
        - hard_penalty: Large penalty for hard constraint violations
        - soft_penalty: Graduated penalty for soft constraints
        - user_penalty: Infinite penalty for user constraint violations
    """

    def __init__(self, rule_engine: RuleEngine, base_score: float = 1000.0, hard_multiplier: float = 1000.0, feasibility_bonus: float = 100.0):
        self.rule_engine = rule_engine
        self.base_score = base_score
        self.hard_multiplier = hard_multiplier
        self.feasibility_bonus = feasibility_bonus

    def calculate_laminate_fitness(self, laminate: "Laminate") -> FitnessResult:
        """
        Calculate fitness for a single laminate.
        
        Args:
            laminate: The laminate to evaluate
            
        Returns:
            FitnessResult with fitness value and breakdown
        """
        evaluation = self.rule_engine.evaluate_laminate(laminate)
        return self._calculate_from_evaluation(evaluation)

    def calculate_sst_fitness(self, sst: "SST") -> FitnessResult:
        """
        Calculate fitness for complete SST.
        
        Args:
            sst: The SST to evaluate
            
        Returns:
            FitnessResult with fitness value and breakdown
        """
        evaluation = self.rule_engine.evaluate_sst(sst)
        return self._calculate_from_evaluation(evaluation)

    def _calculate_from_evaluation(self, evaluation: EvaluationResult) -> FitnessResult:
        """
        Convert evaluation to fitness value.
        """
        # Calculate penalties
        user_penalty = self._calculate_user_penalty(evaluation)
        hard_penalty = self._calculate_hard_penalty(evaluation)
        soft_penalty = self._calculate_soft_penalty(evaluation)

        # Base score
        base = self.base_score

        # Add bonus for feasibility
        if evaluation.is_feasible:
            base += self.feasibility_bonus

        # Calculate final fitness
        fitness = base - hard_penalty - soft_penalty - user_penalty

        # Ensure fitness is not negative infinity
        fitness = max(fitness, -1e9)

        return FitnessResult(
            fitness=fitness,
            is_feasible=evaluation.is_feasible,
            hard_penalty=hard_penalty,
            soft_penalty=soft_penalty,
            user_penalty=user_penalty,
            base_score=base,
            evaluation=evaluation,
        )

    def _calculate_user_penalty(self, evaluation: EvaluationResult) -> float:
        """Calculate penalty for user constraint violations."""
        if not evaluation.user_violations:
            return 0.0

        # User violations have highest penalty
        penalty = 0.0
        for violation in evaluation.user_violations:
            penalty += violation.penalty

        return penalty

    def _calculate_hard_penalty(self, evaluation: EvaluationResult) -> float:
        """Calculate penalty for hard constraint violations."""
        if not evaluation.hard_violations:
            return 0.0

        penalty = 0.0
        for violation in evaluation.hard_violations:
            # Scale by severity
            severity_multiplier = self._severity_to_multiplier(violation.severity, soft=False)
            penalty += violation.penalty * severity_multiplier

        # Apply hard multiplier
        return penalty * self.hard_multiplier

    def _calculate_soft_penalty(self, evaluation: EvaluationResult) -> float:
        """Calculate penalty for soft constraint violations."""
        if not evaluation.soft_violations:
            return 0.0

        penalty = 0.0
        for violation in evaluation.soft_violations:
            severity_multiplier = self._severity_to_multiplier(violation.severity, soft=True)
            penalty += violation.penalty * severity_multiplier

        return penalty

    def _severity_to_multiplier(self, severity, soft: bool = False) -> float:
        """Convert severity to penalty multiplier."""
        from .base import ViolationSeverity

        if soft:
            multipliers = {
                ViolationSeverity.NONE: 0.0,
                ViolationSeverity.MINOR: 0.1,
                ViolationSeverity.MODERATE: 0.25,
                ViolationSeverity.SEVERE: 0.5,
                ViolationSeverity.CRITICAL: 1.0,
            }
        else:
            multipliers = {
                ViolationSeverity.NONE: 0.0,
                ViolationSeverity.MINOR: 0.5,
                ViolationSeverity.MODERATE: 1.0,
                ViolationSeverity.SEVERE: 2.0,
                ViolationSeverity.CRITICAL: 5.0,
            }
        return multipliers.get(severity, 1.0)

    def compare(self, fitness1: float, fitness2: float) -> int:
        """
        Compare two fitness values.
        
        Returns:
            1 if fitness1 > fitness2
            -1 if fitness1 < fitness2
            0 if equal
        """
        if fitness1 > fitness2:
            return 1
        elif fitness1 < fitness2:
            return -1
        return 0

    def is_better(self, fitness1: float, fitness2: float) -> bool:
        """Check if fitness1 is better than fitness2."""
        return fitness1 > fitness2
