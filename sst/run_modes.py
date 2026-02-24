from __future__ import annotations

from enum import Enum


class RunMode(str, Enum):
    TEST = "TEST"
    LIVE = "LIVE"
    LIVE_DIVERSIFIED = "LIVE_DIVERSIFIED"
    LIVE_SMART = "LIVE_SMART"


class LivePhase(str, Enum):
    FINDING_FIRST = "FINDING_FIRST"
    IMPROVING_CURRENT = "IMPROVING_CURRENT"
    STOPPED = "STOPPED"


class LiveNextReason(str, Enum):
    MANUAL = "MANUAL"
    TIME = "TIME"
    PENALTY = "PENALTY"
    PERFECT_ZERO = "PERFECT_ZERO"
    NO_FEASIBLE_MANUAL = "NO_FEASIBLE_MANUAL"
