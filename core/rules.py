from dataclasses import dataclass
from typing import Dict, Tuple, List
import math

@dataclass
class RuleConfig:
    """
    Configuration object for the composite design rules.
    This allows the UI/User to toggle constraints on or off.
    """
    symmetry_enforced: bool = True
    balance_enforced: bool = True
    ten_percent_rule: bool = True
    damtol_rule: bool = True  # Outer plies cannot be 0 degree
    max_contiguity: int = 3   # Max consecutive plies of same angle
    min_percentage: float = 0.10

class InputValidator:
    """
    'The Bouncer': Validates if a set of ply counts is mathematically
    capable of satisfying the rules BEFORE optimization begins.
    """

    @staticmethod
    def validate_feasibility(ply_counts: Dict[int, int], config: RuleConfig) -> Tuple[bool, List[str]]:
        """
        Checks input integrity.
        :param ply_counts: Dict {0: 10, 90: 10, 45: 10, -45: 10}
        :param config: Rule settings
        :return: (is_valid, list_of_errors)
        """
        errors = []

        # 1. Prepare Data
        n_0 = ply_counts.get(0, 0)
        n_90 = ply_counts.get(90, 0)
        n_p45 = ply_counts.get(45, 0)
        n_m45 = ply_counts.get(-45, 0)
        total_plies = n_0 + n_90 + n_p45 + n_m45

        if total_plies == 0:
            return False, ["Total ply count is zero."]

        # 2. Symmetry Check
        if config.symmetry_enforced:
            if total_plies % 2 != 0:
                errors.append(f"Symmetry Violation: Total plies ({total_plies}) must be EVEN.")

        # 3. Balance Check
        if config.balance_enforced:
            if n_p45 != n_m45:
                errors.append(f"Balance Violation: +45° ({n_p45}) and -45° ({n_m45}) counts must be equal.")

        # 4. 10% Rule Check
        if config.ten_percent_rule:
            limit = math.ceil(total_plies * config.min_percentage)

            if n_0 < limit:
                errors.append(f"10% Rule: Not enough 0° plies (Found {n_0}, Need {limit}).")
            if n_90 < limit:
                errors.append(f"10% Rule: Not enough 90° plies (Found {n_90}, Need {limit}).")
            if (n_p45 + n_m45) < limit:
                errors.append(f"10% Rule: Not enough ±45° plies (Found {n_p45+n_m45}, Need {limit}).")

        # 5. Combinatorial Contiguity Check (Pigeonhole Principle)
        # Is it mathematically possible to arrange these plies without creating a block > max_contiguity?
        # Logic: If we have N majority plies, we need at least (N-1)/K 'separator' plies.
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
                    f"(Max capacity: {max_capacity})"
                )

        return len(errors) == 0, errors
