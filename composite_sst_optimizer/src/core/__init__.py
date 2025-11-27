"""
Core package for the Composite SST Optimizer.
"""
from __future__ import annotations

from .constants import Angle, CellState, RulePriority, Defaults, PenaltyWeights, Colors
from .models import (
    Ply,
    PlyDrop,
    Laminate,
    Panel,
    PanelConstraints,
    PanelSet,
    SST,
    SSTCell,
    MatrixLock,
    UserConstraints,
    GAConfig,
    RuleConfig,
    OptimizationConfig,
    SelectionMethod,
    CrossoverMethod,
    MutationMethod,
)
from .utils import angle_utils, validators

__all__ = [
    "Angle",
    "CellState",
    "RulePriority",
    "Defaults",
    "PenaltyWeights",
    "Colors",
    "Ply",
    "PlyDrop",
    "Laminate",
    "Panel",
    "PanelConstraints",
    "PanelSet",
    "SST",
    "SSTCell",
    "MatrixLock",
    "UserConstraints",
    "GAConfig",
    "RuleConfig",
    "OptimizationConfig",
    "SelectionMethod",
    "CrossoverMethod",
    "MutationMethod",
    "angle_utils",
    "validators",
]
