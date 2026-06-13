from __future__ import annotations


DROP_STRATEGY_OPTIONS = [
    (
        "FAST",
        "FAST: Prevent packaging (lightweight)",
        "Discourage adjacent drops; optional surface guard.",
    ),
    (
        "SAWTOOTH",
        "SAWTOOTH: Jagged drop distribution (anti-staircase)",
        "Discourage staircase patterns across boundaries; includes anti-packaging and surface guard.",
    ),
    (
        "SAWTOOTH_ANGLE",
        "SAWTOOTH_ANGLE: Jagged drops per angle (best)",
        "SAWTOOTH + prefers jagged drop-front valleys within each angle (0/90/+45/-45).",
    ),
    (
        "PLY_DROP_ALTERNATION",
        "PLY_DROP_ALTERNATION: Alternating same-angle drops",
        "Prioritizes alternating same-angle drops across consecutive boundaries; retains anti-packaging and surface guard.",
    ),
    (
        "SAME_ANGLE_ORDER_BREAK",
        "SAME_ANGLE_ORDER_BREAK: Break same-angle order",
        "Prioritizes breaking monotonic row order within the same angle over a configurable row window, then applies same-angle alternation, anti-packaging, and surface guard.",
    ),
]


__all__ = ["DROP_STRATEGY_OPTIONS"]
