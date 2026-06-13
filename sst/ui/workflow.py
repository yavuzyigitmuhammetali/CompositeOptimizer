from __future__ import annotations

from enum import IntEnum


WORKFLOW_VARIANT_STAGED = "staged"
WORKFLOW_VARIANT_CLASSIC = "classic"
DEFAULT_GLOBAL_TOP_N = 20
SOLVE_LAST_CONFIG_SETTINGS_KEY = "solve/last_config_json"


class WorkflowStep(IntEnum):
    INPUTS = 1
    RULES = 2
    SOLVE = 3
    RESULTS = 4


__all__ = [
    "DEFAULT_GLOBAL_TOP_N",
    "SOLVE_LAST_CONFIG_SETTINGS_KEY",
    "WORKFLOW_VARIANT_CLASSIC",
    "WORKFLOW_VARIANT_STAGED",
    "WorkflowStep",
]
