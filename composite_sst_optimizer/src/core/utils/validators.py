"""
Input validation utilities.

Comprehensive validation for all user inputs before optimization.
"""
from __future__ import annotations

from typing import List, Tuple, Optional
from dataclasses import dataclass

from ..constants import Angle
from ..models.panel import PanelSet
from ..models.user_constraints import UserConstraints


@dataclass
class ValidationResult:
    """Result of validation check."""

    is_valid: bool
    errors: List[str]
    warnings: List[str]

    @classmethod
    def valid(cls) -> ValidationResult:
        return cls(is_valid=True, errors=[], warnings=[])

    @classmethod
    def invalid(cls, errors: List[str], warnings: Optional[List[str]] = None) -> ValidationResult:
        return cls(is_valid=False, errors=errors, warnings=warnings or [])


def validate_panel_configuration(ply_counts: List[int]) -> ValidationResult:
    """
    Validate panel ply counts.
    
    Rules:
    - At least one panel
    - All ply counts >= 4
    - Ply counts in descending order (thick to thin)
    - All ply counts must be even (for symmetry)
    """
    errors: List[str] = []
    warnings: List[str] = []

    if not ply_counts:
        errors.append("At least one panel is required")
        return ValidationResult.invalid(errors)

    for i, count in enumerate(ply_counts):
        if count < 4:
            errors.append(f"Panel {i}: ply count ({count}) must be at least 4")

        if count % 2 != 0:
            warnings.append(f"Panel {i}: odd ply count ({count}) - center ply will straddle mid-plane")

    for i in range(1, len(ply_counts)):
        if ply_counts[i] > ply_counts[i-1]:
            errors.append(
                f"Panel {i}: ply count ({ply_counts[i]}) exceeds "
                f"previous panel ({ply_counts[i-1]}) - must be descending"
            )

    if errors:
        return ValidationResult.invalid(errors, warnings)

    return ValidationResult(is_valid=True, errors=[], warnings=warnings)


def validate_user_constraints(constraints: UserConstraints) -> ValidationResult:
    """
    Comprehensive validation of user constraints.
    """
    errors = constraints.validate()

    if errors:
        return ValidationResult.invalid(errors)

    return ValidationResult.valid()


def validate_balance_feasibility(panel_ply_count: int,
                                  plus45_target: int,
                                  minus45_target: int) -> ValidationResult:
    """
    Check if balance can be achieved with given targets.
    """
    errors: List[str] = []

    if plus45_target != minus45_target:
        errors.append(
            f"Balance requires equal ±45° counts: +45°={plus45_target}, -45°={minus45_target}"
        )

    return ValidationResult.invalid(errors) if errors else ValidationResult.valid()


def validate_symmetry_feasibility(ply_count: int,
                                   locked_positions: List[Tuple[int, Angle]]) -> ValidationResult:
    """
    Check if symmetry can be achieved with locked positions.
    """
    errors: List[str] = []

    locked_dict = {pos: angle for pos, angle in locked_positions}

    for pos, angle in locked_positions:
        mirror_pos = ply_count - 1 - pos

        if mirror_pos in locked_dict:
            if locked_dict[mirror_pos] != angle:
                errors.append(
                    f"Symmetry conflict: position {pos} ({angle.value}°) vs "
                    f"mirror position {mirror_pos} ({locked_dict[mirror_pos].value}°)"
                )

    return ValidationResult.invalid(errors) if errors else ValidationResult.valid()
