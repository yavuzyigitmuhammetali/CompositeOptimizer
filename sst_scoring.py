"""Backward-compatible scoring facade for legacy imports.

New code should prefer importing from `sst.scoring`. This module remains
intentionally import-compatible for existing scripts, tests, and documentation.
"""

from sst.scoring.dropoff import drop_events_from_grid, drop_quality_metrics
from sst.scoring.scoring import (
    ANGLE_SET,
    ANGLE_STRINGS,
    ScoreMetrics,
    _active_rows,
    _adjacent_pairs,
    _in_band,
    orientation_percentage_violations,
    score_sst,
)

__all__ = [
    "ANGLE_SET",
    "ANGLE_STRINGS",
    "ScoreMetrics",
    "drop_events_from_grid",
    "drop_quality_metrics",
    "_active_rows",
    "_adjacent_pairs",
    "_in_band",
    "orientation_percentage_violations",
    "score_sst",
]
