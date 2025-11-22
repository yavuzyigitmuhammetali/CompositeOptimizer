from dataclasses import dataclass
from typing import Dict, Tuple, List
import math

@dataclass
class RuleConfig:
    """
    Configuration object for the composite design rules.
    This allows the UI/User to toggle constraints on or off.

    Phase 9.6 Update: Added disorientation_rule flag.
    """
    symmetry_enforced: bool = True
    balance_enforced: bool = True
    ten_percent_rule: bool = True
    damtol_rule: bool = True  # Outer plies cannot be 0 degree
    disorientation_rule: bool = True  # Max 45° angle jump between adjacent plies
    max_contiguity: int = 3   # Max consecutive plies of same angle
    min_percentage: float = 0.10

class InputValidator:
    """
    'The Bouncer': Validates if a set of ply counts is mathematically
    capable of satisfying the rules BEFORE optimization begins.

    Phase 9.5 Update: Respects RuleConfig flags strictly.
    - If a rule is disabled, validation is relaxed for that constraint.
    - Enables "Full Flexibility" mode where users can override defaults.
    """

    @staticmethod
    def validate_feasibility(ply_counts: Dict[int, int], config: RuleConfig) -> Tuple[bool, List[str]]:
        """
        Checks input integrity based on active rules.

        :param ply_counts: Dict {0: 10, 90: 10, 45: 10, -45: 10}
        :param config: Rule settings (controls which validations are active)
        :return: (is_valid, list_of_errors)

        Phase 9.5: Each validation only runs if its flag is True in config.
        """
        errors = []

        # 1. Prepare Data
        n_0 = ply_counts.get(0, 0)
        n_90 = ply_counts.get(90, 0)
        n_p45 = ply_counts.get(45, 0)
        n_m45 = ply_counts.get(-45, 0)
        total_plies = n_0 + n_90 + n_p45 + n_m45

        # Basic sanity check (always required)
        if total_plies == 0:
            return False, ["Total ply count is zero. At least one ply is required."]

        # 2. Symmetry Check (CONDITIONAL - Only if enforced)
        if config.symmetry_enforced:
            if total_plies % 2 != 0:
                errors.append(
                    f"Symmetry Violation: Total plies ({total_plies}) must be EVEN. "
                    f"Disable 'Symmetry' rule to allow odd counts."
                )
        # If symmetry is disabled, odd numbers are allowed!

        # 3. Balance Check (CONDITIONAL - Only if enforced)
        if config.balance_enforced:
            if n_p45 != n_m45:
                errors.append(
                    f"Balance Violation: +45° ({n_p45}) and -45° ({n_m45}) counts must be equal. "
                    f"Disable 'Balance' rule to allow unequal counts."
                )
        # If balance is disabled, unequal ±45 is allowed!

        # 4. 10% Rule Check (CONDITIONAL - Only if enforced)
        if config.ten_percent_rule:
            limit = math.ceil(total_plies * config.min_percentage)

            if n_0 < limit:
                errors.append(
                    f"10% Rule: Not enough 0° plies (Found {n_0}, Need ≥{limit}). "
                    f"Disable '10% Rule' to allow fewer plies."
                )
            if n_90 < limit:
                errors.append(
                    f"10% Rule: Not enough 90° plies (Found {n_90}, Need ≥{limit}). "
                    f"Disable '10% Rule' to allow fewer plies."
                )
            if (n_p45 + n_m45) < limit:
                errors.append(
                    f"10% Rule: Not enough ±45° plies (Found {n_p45+n_m45}, Need ≥{limit}). "
                    f"Disable '10% Rule' to allow fewer plies."
                )
        # If 10% rule is disabled, any percentage is allowed!

        # 5. Combinatorial Contiguity Check (CONDITIONAL - Only if limit > 0)
        # Is it mathematically possible to arrange these plies without creating a block > max_contiguity?
        # Logic: If we have N majority plies, we need at least (N-1)/K 'separator' plies.
        if config.max_contiguity > 0:  # Only check if contiguity is enforced
            limit = config.max_contiguity
            angles = [0, 90, 45, -45]
            counts = {0: n_0, 90: n_90, 45: n_p45, -45: n_m45}

            for angle in angles:
                count_major = counts[angle]
                count_others = total_plies - count_major

                # Theoretical max capacity for this angle given the separators
                # Example: 2 separators can support: [000] X [000] X [000] -> (2+1)*3 = 9 zeros.
                max_capacity = (count_others + 1) * limit

                if count_major > max_capacity:
                    errors.append(
                        f"Contiguity Impossible: Too many {angle}° plies ({count_major}). "
                        f"With only {count_others} other plies, a block of >{limit} is unavoidable. "
                        f"(Max capacity: {max_capacity}). Set max_contiguity=0 to disable this check."
                    )
        # If max_contiguity is 0, no contiguity validation!

        return len(errors) == 0, errors
