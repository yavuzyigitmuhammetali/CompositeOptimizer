"""UI Panel components.

Avoid importing Qt-heavy modules at package import time so non-UI helpers can be
used in headless environments.
"""

from __future__ import annotations

from typing import Any

__all__ = ["RuleSetPanel", "BasicModePanel", "SolveModePanel", "ResultsPanel"]


def __getattr__(name: str) -> Any:
    if name == "RuleSetPanel":
        from sst.ui.panels.rule_panel import RuleSetPanel

        return RuleSetPanel
    if name == "BasicModePanel":
        from sst.ui.panels.basic_mode_panel import BasicModePanel

        return BasicModePanel
    if name == "SolveModePanel":
        from sst.ui.panels.solve_mode_panel import SolveModePanel

        return SolveModePanel
    if name == "ResultsPanel":
        from sst.ui.panels.results_panel import ResultsPanel

        return ResultsPanel
    raise AttributeError(name)
