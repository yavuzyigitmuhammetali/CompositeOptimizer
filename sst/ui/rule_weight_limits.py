"""Shared rule-weight limits/helpers that do not depend on Qt."""
from __future__ import annotations

DEFAULT_RULE_WEIGHT_MAX = 1_000
ABSOLUTE_RULE_WEIGHT_MAX = 99_999


def normalize_rule_weight_max(value: object) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = DEFAULT_RULE_WEIGHT_MAX
    return max(1, min(ABSOLUTE_RULE_WEIGHT_MAX, parsed))


__all__ = [
    "DEFAULT_RULE_WEIGHT_MAX",
    "ABSOLUTE_RULE_WEIGHT_MAX",
    "normalize_rule_weight_max",
]
