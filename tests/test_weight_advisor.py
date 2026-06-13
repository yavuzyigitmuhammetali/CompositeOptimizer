from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from sst.ui.test_pipeline.controller import (
    _active_soft_rules,
    compute_weight_recommendations,
)


def test_weight_advisor_inverse_ratio_set_matches_example():
    active_soft_rules = [
        {"name": "RuleA", "weight": 100},
        {"name": "RuleB", "weight": 100},
        {"name": "RuleC", "weight": 100},
    ]
    rule_report = {
        "RuleA": {"penalty": 200, "count": 20},
        "RuleB": {"penalty": 600, "count": 8},
        "RuleC": {"penalty": 1200, "count": 8},
    }

    recommendations = compute_weight_recommendations(
        rule_report=rule_report,
        active_soft_rules=active_soft_rules,
        max_weight=1000,
    )

    suggested = {item.rule_name: int(item.suggested_weight) for item in recommendations}
    assert suggested["RuleA"] == 6
    assert suggested["RuleB"] == 2
    assert suggested["RuleC"] == 1


def test_weight_advisor_inverse_ratio_set_matches_coprime_example():
    active_soft_rules = [
        {"name": "RuleA", "weight": 100},
        {"name": "RuleB", "weight": 100},
        {"name": "RuleC", "weight": 100},
    ]
    rule_report = {
        "RuleA": {"penalty": 3},
        "RuleB": {"penalty": 5},
        "RuleC": {"penalty": 7},
    }

    recommendations = compute_weight_recommendations(
        rule_report=rule_report,
        active_soft_rules=active_soft_rules,
        max_weight=1000,
    )

    suggested = {item.rule_name: int(item.suggested_weight) for item in recommendations}
    assert suggested["RuleA"] == 35
    assert suggested["RuleB"] == 21
    assert suggested["RuleC"] == 15


def test_weight_advisor_uses_lcm_inverse_ratio_for_close_penalties():
    active_soft_rules = [
        {"name": "RuleA", "weight": 100},
        {"name": "RuleB", "weight": 100},
        {"name": "RuleC", "weight": 100},
    ]
    rule_report = {
        "RuleA": {"penalty": 100, "count": 5},
        "RuleB": {"penalty": 95, "count": 4},
        "RuleC": {"penalty": 105, "count": 5},
    }

    recommendations = compute_weight_recommendations(
        rule_report=rule_report,
        active_soft_rules=active_soft_rules,
        max_weight=1000,
    )

    suggested = {item.rule_name: int(item.suggested_weight) for item in recommendations}
    assert suggested == {"RuleA": 399, "RuleB": 420, "RuleC": 380}


def test_weight_advisor_scales_when_lcm_inverse_ratio_exceeds_weight_max():
    active_soft_rules = [
        {"name": "RuleA", "weight": 100},
        {"name": "RuleB", "weight": 100},
        {"name": "RuleC", "weight": 100},
    ]
    rule_report = {
        "RuleA": {"penalty": 3},
        "RuleB": {"penalty": 5},
        "RuleC": {"penalty": 7},
    }

    recommendations = compute_weight_recommendations(
        rule_report=rule_report,
        active_soft_rules=active_soft_rules,
        max_weight=20,
    )

    suggested = {item.rule_name: int(item.suggested_weight) for item in recommendations}
    assert suggested["RuleA"] == 20
    assert suggested["RuleB"] == 12
    assert suggested["RuleC"] == 9


def test_weight_advisor_reduces_by_gcd_after_integer_rounding():
    active_soft_rules = [
        {"name": "RuleA", "weight": 100},
        {"name": "RuleB", "weight": 100},
        {"name": "RuleC", "weight": 100},
    ]
    rule_report = {
        "RuleA": {"penalty": 1},
        "RuleB": {"penalty": 250},
        "RuleC": {"penalty": 250},
    }

    recommendations = compute_weight_recommendations(
        rule_report=rule_report,
        active_soft_rules=active_soft_rules,
        max_weight=1000,
    )

    suggested = {item.rule_name: int(item.suggested_weight) for item in recommendations}
    assert suggested["RuleA"] == 250
    assert suggested["RuleB"] == 1
    assert suggested["RuleC"] == 1


def test_weight_advisor_can_raise_underrepresented_rule():
    active_soft_rules = [
        {"name": "RuleA", "weight": 100},
        {"name": "RuleB", "weight": 100},
        {"name": "RuleC", "weight": 100},
        {"name": "RuleD", "weight": 100},
    ]
    rule_report = {
        "RuleA": {"penalty": 1200, "count": 8},
        "RuleB": {"penalty": 1100, "count": 7},
        "RuleC": {"penalty": 900, "count": 6},
        "RuleD": {"penalty": 40, "count": 1},
    }

    recommendations = compute_weight_recommendations(
        rule_report=rule_report,
        active_soft_rules=active_soft_rules,
        max_weight=1000,
    )

    suggested = {item.rule_name: int(item.suggested_weight) for item in recommendations}
    assert suggested["RuleD"] > suggested["RuleA"]
    assert suggested["RuleD"] > suggested["RuleB"]
    assert suggested["RuleD"] > suggested["RuleC"]


def test_weight_advisor_detects_ratio_outlier_below_share_threshold():
    active_soft_rules = [{"name": f"Rule{i}", "weight": 120} for i in range(1, 11)]
    rule_report = {
        "Rule1": {"penalty": 5200, "count": 8},
        "Rule2": {"penalty": 1000, "count": 6},
        "Rule3": {"penalty": 980, "count": 5},
        "Rule4": {"penalty": 1020, "count": 6},
        "Rule5": {"penalty": 970, "count": 5},
        "Rule6": {"penalty": 990, "count": 6},
        "Rule7": {"penalty": 1010, "count": 6},
        "Rule8": {"penalty": 995, "count": 6},
        "Rule9": {"penalty": 985, "count": 5},
        "Rule10": {"penalty": 1005, "count": 6},
    }

    recommendations = compute_weight_recommendations(
        rule_report=rule_report,
        active_soft_rules=active_soft_rules,
        max_weight=1000,
    )

    suggested = {item.rule_name: int(item.suggested_weight) for item in recommendations}
    assert suggested["Rule1"] == min(suggested.values())
    assert max(suggested.values()) > 1


def test_active_soft_rules_includes_drop_off_strategy_weight():
    request = {
        "rules": [
            {
                "name": "GeneralDisorientation",
                "enabled": True,
                "mode": "SOFT",
                "weight": 200,
            },
        ],
        "drop_off": {
            "enabled": True,
            "strategy_id": "FAST",
            "weight": 987,
            "params": {},
        },
    }
    soft_rules = _active_soft_rules(request)

    names = {str(item.get("name")) for item in soft_rules}
    assert "GeneralDisorientation" in names
    assert "DropOffStrategy" in names

    drop = [item for item in soft_rules if item.get("name") == "DropOffStrategy"]
    assert drop and int(drop[0].get("weight", 0)) == 987


def test_weight_advisor_returns_all_ones_when_all_penalties_zero():
    active_soft_rules = [
        {"name": "RuleA", "weight": 500},
        {"name": "RuleB", "weight": 25},
        {"name": "RuleC", "weight": 999},
        {"name": "RuleD", "weight": 7},
    ]
    rule_report = {
        "RuleA": {"penalty": 0},
        "RuleB": {"penalty": 0},
        "RuleC": {"penalty": 0},
        "RuleD": {"penalty": 0},
    }

    recommendations = compute_weight_recommendations(
        rule_report=rule_report,
        active_soft_rules=active_soft_rules,
        max_weight=1000,
    )

    suggested = {item.rule_name: int(item.suggested_weight) for item in recommendations}
    assert suggested == {"RuleA": 1, "RuleB": 1, "RuleC": 1, "RuleD": 1}
