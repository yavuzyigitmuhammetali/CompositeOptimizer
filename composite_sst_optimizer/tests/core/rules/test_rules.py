"""
Tests for Rule Engine.
"""
from __future__ import annotations

import pytest

from src.core.models.laminate import Laminate
from src.core.rules import (
    RuleEngine,
    FitnessCalculator,
    SymmetryRule,
    BalanceRule,
    ContiguityRule,
    DisorientationRule,
)


class TestSymmetryRule:
    def test_symmetric_laminate_passes(self) -> None:
        # [45/-45/0/90/90/0/-45/45]
        laminate = Laminate.from_angles([45, -45, 0, 90, 90, 0, -45, 45])
        rule = SymmetryRule()
        result = rule.check_laminate(laminate)
        assert result.passed
        assert len(result.violations) == 0

    def test_asymmetric_laminate_fails(self) -> None:
        # [45/-45/0/90/0/0/-45/45] - asymmetric at position 3
        laminate = Laminate.from_angles([45, -45, 0, 90, 0, 0, -45, 45])
        rule = SymmetryRule()
        result = rule.check_laminate(laminate)
        assert not result.passed
        assert len(result.violations) > 0


class TestBalanceRule:
    def test_balanced_laminate_passes(self) -> None:
        # Equal +45 and -45
        laminate = Laminate.from_angles([45, -45, 0, 90, 90, 0, -45, 45])
        rule = BalanceRule()
        result = rule.check_laminate(laminate)
        assert result.passed

    def test_unbalanced_laminate_fails(self) -> None:
        # More +45 than -45
        laminate = Laminate.from_angles([45, 45, 0, 90, 90, 0, -45, 45])
        rule = BalanceRule()
        result = rule.check_laminate(laminate)
        assert not result.passed


class TestContiguityRule:
    def test_within_limit_passes(self) -> None:
        # Max 3 consecutive same angle
        laminate = Laminate.from_angles([0, 0, 0, 45, -45, 90, 90, 90])
        rule = ContiguityRule(max_consecutive=4)
        result = rule.check_laminate(laminate)
        assert result.passed

    def test_exceeds_limit_fails(self) -> None:
        # 5 consecutive 0s
        laminate = Laminate.from_angles([0, 0, 0, 0, 0, 45, -45, 90])
        rule = ContiguityRule(max_consecutive=4)
        result = rule.check_laminate(laminate)
        assert not result.passed


class TestDisorientationRule:
    def test_valid_transitions_pass(self) -> None:
        # All transitions ≤ 45°
        laminate = Laminate.from_angles([0, 45, 90, 45, 0, -45, -45, 0])
        rule = DisorientationRule(max_angle_change=45)
        result = rule.check_laminate(laminate)
        assert result.passed

    def test_invalid_transition_fails(self) -> None:
        # 0° to 90° = 90° change
        laminate = Laminate.from_angles([0, 90, 45, -45])
        rule = DisorientationRule(max_angle_change=45)
        result = rule.check_laminate(laminate)
        assert not result.passed


class TestRuleEngine:
    def test_engine_initialization(self) -> None:
        engine = RuleEngine()
        assert len(engine.rules) > 0

    def test_engine_evaluation(self) -> None:
        laminate = Laminate.from_angles([45, -45, 0, 90, 90, 0, -45, 45])
        engine = RuleEngine()
        result = engine.evaluate_laminate(laminate)
        assert result.passed  # This is a valid laminate


class TestFitnessCalculator:
    def test_feasible_solution_has_positive_fitness(self) -> None:
        laminate = Laminate.from_angles([45, -45, 0, 90, 90, 0, -45, 45])
        engine = RuleEngine()
        calculator = FitnessCalculator(engine)
        result = calculator.calculate_laminate_fitness(laminate)
        assert result.fitness > 0
        assert result.is_feasible


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
