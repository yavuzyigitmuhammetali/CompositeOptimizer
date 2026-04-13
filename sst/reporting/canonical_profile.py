from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict


CANONICAL_EVALUATION_PROFILE: Dict[str, Any] = {
    "profile_id": "sst-external-eval-v1",
    "source": "docs/Stacking Rules.pdf + sst/rules/*",
    "language": "tr",
    "rule_scope": [
        "Symmetry",
        "Balance",
        "OrientationPercentage",
        "ExternalPlies",
        "RegularDistribution",
        "MaxGrouping",
        "BucklingPlacement",
        "LateralBending",
        "Coupling",
        "InterlaminarShear",
        "GeneralDisorientation",
        "DropOffStrategy",
        "NoSurfaceDrop",
        "NoNearMidplaneDrop",
        "PanelValidation",
    ],
    "parameters": {
        "orientation": {"min_pct": 0.08, "max_pct": 0.67},
        "max_grouping": {"recommended_max": 3, "absolute_max": 4},
        "external_plies": {"required_surface_pairs": 2},
        "surface_drop": {"n_surface": 2},
        "core_drop": {"n_core": 1},
        "drop_uniform_window": 3,
        "drop_uniform_k": 1,
        "drop_package_window": 2,
        "drop_package_k": 1,
        "material_coupling": {
            "extensional_warn": 0.05,
            "extensional_fail": 0.12,
            "membrane_bending_warn": 0.05,
            "membrane_bending_fail": 0.12,
            "bending_twist_warn": 0.05,
            "bending_twist_fail": 0.12,
        },
    },
}


def canonical_parameters() -> Dict[str, Any]:
    return deepcopy(CANONICAL_EVALUATION_PROFILE["parameters"])


__all__ = ["CANONICAL_EVALUATION_PROFILE", "canonical_parameters"]
