"""
Drop Manager - Phase 9.5 Hybrid Control Update.
Supports both Auto-Taper and Explicit Panel Definition modes.
"""
import numpy as np
from typing import Dict, Optional, List
from core.sst import SST
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45


class DropManager:
    """
    Automates the creation of drop-off patterns for multi-panel structures.

    Phase 9.5 Update: Hybrid Mode Support
    - Auto Mode: Uses intelligent staggered dropping
    - Manual Mode: Drops specific ply types to match explicit targets
    """

    @staticmethod
    def optimize_sst_drops(
        sst: SST,
        panel_targets: Optional[Dict[int, int]] = None,
        explicit_targets: Optional[Dict[int, Dict[int, int]]] = None,
        drop_strategy: str = "balanced"
    ):
        """
        Populates the SST panel masks based on targets.

        Phase 9.5+: Supports three modes:

        Mode 1: Auto-Taper (panel_targets only)
            :param panel_targets: Dict {panel_idx: total_ply_count}
            Uses staggered dropping to achieve target counts.

        Mode 2: Explicit Definition (explicit_targets only)
            :param explicit_targets: Dict {panel_idx: {0: n_0, 90: n_90, 45: n_45, -45: n_m45}}
            Drops specific ply types to match exact angle distributions.

        Mode 3: VMD Hybrid (BOTH panel_targets and explicit_targets)
            Uses panel_targets for total counts AND explicit_targets for angle-aware dropping.
            This ensures per-panel angle requirements are met precisely.

        :param sst: The SST object with Master Guide Stack set
        :param drop_strategy: "balanced" | "drop_90_first" | "drop_0_first"
        :return: Modified SST with panel_masks populated
        """

        if explicit_targets is not None and panel_targets is not None:
            # VMD HYBRID MODE: Target-aware dropping with explicit angle requirements
            return DropManager._apply_hybrid_drops(sst, panel_targets, explicit_targets, drop_strategy)
        elif explicit_targets is not None:
            # MANUAL MODE: Explicit panel definitions only
            return DropManager._apply_explicit_drops(sst, explicit_targets, drop_strategy)
        elif panel_targets is not None:
            # AUTO MODE: Staggered dropping
            return DropManager._apply_auto_drops(sst, panel_targets)
        else:
            raise ValueError("Either panel_targets or explicit_targets must be provided")

    @staticmethod
    def _apply_auto_drops(sst: SST, panel_targets: Dict[int, int]) -> SST:
        """
        Auto Mode: Use staggered dropping (existing logic).

        :param sst: SST object
        :param panel_targets: Dict {panel_idx: target_ply_count}
        :return: SST with auto-generated masks
        """
        for p_idx, target in panel_targets.items():
            # Use the intelligent heuristic method
            mask = sst.generate_staggered_drop_mask(target)
            sst.panel_masks[p_idx] = mask

        return sst

    @staticmethod
    def _apply_hybrid_drops(
        sst: SST,
        panel_targets: Dict[int, int],
        explicit_targets: Dict[int, Dict[int, int]],
        drop_strategy: str = "balanced"
    ) -> SST:
        """
        VMD Hybrid Mode: Target-aware dropping that respects per-panel angle requirements.

        This is the critical enhancement for Advanced VMD Mode. Instead of blindly
        dropping plies based only on geometry (balanced/symmetry), this method:
        1. Calculates surplus/deficit for each angle per panel
        2. Preferentially drops plies with POSITIVE SURPLUS (excess material)
        3. Avoids dropping plies with ZERO/NEGATIVE SURPLUS (at or below target)
        4. Falls back to symmetry/balance when multiple plies have equal surplus

        :param sst: SST object
        :param panel_targets: Dict {panel_idx: total_ply_count}
        :param explicit_targets: Dict {panel_idx: {angle: count}}
        :param drop_strategy: How to prioritize drops when surplus is equal
        :return: SST with target-aware masks
        """
        # Mapping from degrees to ply codes
        angle_to_code = {0: PLY_0, 90: PLY_90, 45: PLY_45, -45: PLY_M45}
        code_to_angle = {v: k for k, v in angle_to_code.items()}

        # Count master stack distribution
        master_counts = DropManager._count_ply_distribution(sst.guide_stack)

        for p_idx, target_total in panel_targets.items():
            # Get explicit angle targets for this panel
            target_counts = explicit_targets.get(p_idx, {0: 0, 90: 0, 45: 0, -45: 0})

            # Calculate how many total plies to DROP
            current_total = len(sst.guide_stack)
            total_drops_needed = current_total - target_total

            if total_drops_needed <= 0:
                # No drops needed, keep everything
                mask = np.ones(len(sst.guide_stack), dtype=bool)
                sst.panel_masks[p_idx] = mask
                continue

            # Create target-aware drop mask
            mask = DropManager._create_target_aware_drop_mask(
                sst.guide_stack,
                target_counts,
                total_drops_needed,
                drop_strategy
            )

            sst.panel_masks[p_idx] = mask

        return sst

    @staticmethod
    def _apply_explicit_drops(
        sst: SST,
        explicit_targets: Dict[int, Dict[int, int]],
        drop_strategy: str = "balanced"
    ) -> SST:
        """
        Manual Mode: Drop specific ply types to match explicit targets.

        Algorithm:
        1. Count current ply distribution in guide stack
        2. Calculate difference (master - target)
        3. Identify which plies to drop based on strategy
        4. Create mask with those plies removed

        :param sst: SST object
        :param explicit_targets: Dict {panel_idx: {0: n_0, 90: n_90, ...}}
        :param drop_strategy: How to prioritize drops
        :return: SST with custom masks
        """
        # Mapping from degrees to ply codes
        angle_to_code = {0: PLY_0, 90: PLY_90, 45: PLY_45, -45: PLY_M45}
        code_to_angle = {v: k for k, v in angle_to_code.items()}

        # Count master stack distribution
        master_counts = DropManager._count_ply_distribution(sst.guide_stack)

        for p_idx, target_counts in explicit_targets.items():
            # Calculate how many of each type to DROP
            drops_needed = {}
            for angle in [0, 90, 45, -45]:
                master_n = master_counts.get(angle, 0)
                target_n = target_counts.get(angle, 0)
                drops_needed[angle] = max(0, master_n - target_n)

            # Create drop mask
            mask = DropManager._create_targeted_drop_mask(
                sst.guide_stack,
                drops_needed,
                drop_strategy
            )

            sst.panel_masks[p_idx] = mask

        return sst

    @staticmethod
    def _count_ply_distribution(stack: np.ndarray) -> Dict[int, int]:
        """
        Count how many plies of each angle are in the stack.

        :param stack: Laminate stack (encoded as PLY_X values)
        :return: Dict {angle_degrees: count}
        """
        code_to_angle = {PLY_0: 0, PLY_90: 90, PLY_45: 45, PLY_M45: -45}

        counts = {0: 0, 90: 0, 45: 0, -45: 0}
        for ply_code in stack:
            angle = code_to_angle.get(ply_code)
            if angle is not None:
                counts[angle] += 1

        return counts

    @staticmethod
    def _create_targeted_drop_mask(
        guide_stack: np.ndarray,
        drops_needed: Dict[int, int],
        strategy: str = "balanced"
    ) -> np.ndarray:
        """
        Create a drop mask that removes specific ply types.

        Strategy Options:
        - "balanced": Drop evenly from center outward (symmetry-aware)
        - "drop_90_first": Prioritize dropping 90° plies first
        - "drop_0_first": Prioritize dropping 0° plies first
        - "outer_first": Drop from outer surface inward

        :param guide_stack: Master laminate
        :param drops_needed: Dict {angle: num_to_drop}
        :param strategy: Drop strategy
        :return: Boolean mask (True = keep, False = drop)
        """
        n_plies = len(guide_stack)
        mask = np.ones(n_plies, dtype=bool)  # Start with all kept

        angle_to_code = {0: PLY_0, 90: PLY_90, 45: PLY_45, -45: PLY_M45}

        # Build drop candidate lists for each angle
        drop_candidates = {angle: [] for angle in [0, 90, 45, -45]}

        for i, ply_code in enumerate(guide_stack):
            if ply_code == PLY_0:
                drop_candidates[0].append(i)
            elif ply_code == PLY_90:
                drop_candidates[90].append(i)
            elif ply_code == PLY_45:
                drop_candidates[45].append(i)
            elif ply_code == PLY_M45:
                drop_candidates[-45].append(i)

        # Apply strategy to reorder candidates
        if strategy == "balanced":
            # Drop from center outward (preserves symmetry best)
            half = n_plies // 2
            for angle in drop_candidates:
                candidates = drop_candidates[angle]
                # Sort by distance from center
                candidates.sort(key=lambda idx: abs(idx - half))

        elif strategy == "drop_90_first":
            # 90° has priority, drop from center
            pass  # Candidates already in order

        elif strategy == "drop_0_first":
            # 0° has priority
            pass

        elif strategy == "outer_first":
            # Drop from surface (0, n-1) inward
            for angle in drop_candidates:
                candidates = drop_candidates[angle]
                # Sort by distance from edges (outer first)
                candidates.sort(key=lambda idx: min(idx, n_plies - 1 - idx))

        # Execute drops
        for angle, num_to_drop in drops_needed.items():
            candidates = drop_candidates[angle]
            # Drop the first N candidates
            for i in range(min(num_to_drop, len(candidates))):
                drop_idx = candidates[i]
                mask[drop_idx] = False

        return mask

    @staticmethod
    def _create_target_aware_drop_mask(
        guide_stack: np.ndarray,
        target_counts: Dict[int, int],
        total_drops_needed: int,
        strategy: str = "balanced"
    ) -> np.ndarray:
        """
        Create a drop mask using TARGET-AWARE SCORING.

        This is the intelligence that fixes the VMD violation issue. Instead of
        blindly dropping plies based on geometry, we:
        1. Calculate SURPLUS for each angle (current - target)
        2. Assign LOW PENALTY to plies with POSITIVE SURPLUS (we have excess)
        3. Assign HIGH PENALTY to plies with ZERO/NEGATIVE SURPLUS (at/below target)
        4. Use symmetry/balance as tie-breaker when surplus is equal

        :param guide_stack: Master laminate
        :param target_counts: Target counts for this panel {angle: count}
        :param total_drops_needed: Total number of plies to drop
        :param strategy: "balanced" | "drop_90_first" | "drop_0_first" | "outer_first"
        :return: Boolean mask (True = keep, False = drop)
        """
        n_plies = len(guide_stack)
        mask = np.ones(n_plies, dtype=bool)  # Start with all kept

        angle_to_code = {0: PLY_0, 90: PLY_90, 45: PLY_45, -45: PLY_M45}
        code_to_angle = {v: k for k, v in angle_to_code.items()}

        # Step 1: Count current distribution
        current_counts = DropManager._count_ply_distribution(guide_stack)

        # Step 2: Calculate SURPLUS for each angle
        surplus = {}
        for angle in [0, 90, 45, -45]:
            current = current_counts.get(angle, 0)
            target = target_counts.get(angle, 0)
            surplus[angle] = current - target

        # Step 3: Build drop candidates with SCORING
        candidates = []  # List of (score, ply_index, angle)

        half = n_plies // 2  # For symmetry calculations

        for i, ply_code in enumerate(guide_stack):
            angle = code_to_angle.get(ply_code)
            if angle is None:
                continue

            # BASE SCORE: Surplus-based penalty
            # Positive surplus = LOW penalty (preferred drop)
            # Zero/negative surplus = HIGH penalty (avoid drop)
            angle_surplus = surplus[angle]

            if angle_surplus > 0:
                # We have EXCESS of this angle - LOW PENALTY (preferred drop)
                base_penalty = -angle_surplus  # More surplus = lower penalty
            else:
                # We are AT or BELOW target - HIGH PENALTY (avoid drop)
                base_penalty = 1000 + abs(angle_surplus)  # Below target = huge penalty

            # SECONDARY SCORE: Geometry-based tie-breaker
            if strategy == "balanced":
                # Prefer dropping from center (maintains symmetry)
                geometry_penalty = abs(i - half)
            elif strategy == "outer_first":
                # Prefer dropping from edges
                geometry_penalty = -min(i, n_plies - 1 - i)
            else:
                # No geometry preference
                geometry_penalty = 0

            # TERTIARY SCORE: Strategy-based angle priority
            if strategy == "drop_90_first" and angle == 90:
                strategy_bonus = -50  # Boost 90° drops
            elif strategy == "drop_0_first" and angle == 0:
                strategy_bonus = -50  # Boost 0° drops
            else:
                strategy_bonus = 0

            # TOTAL SCORE (lower is better for dropping)
            total_score = base_penalty + (0.1 * geometry_penalty) + strategy_bonus

            candidates.append((total_score, i, angle))

        # Step 4: Sort candidates by score (lowest score = best drop candidate)
        candidates.sort(key=lambda x: x[0])

        # Step 5: Execute drops, tracking angle counts dynamically
        dropped_counts = {0: 0, 90: 0, 45: 0, -45: 0}

        for score, drop_idx, angle in candidates:
            if total_drops_needed <= 0:
                break

            # Check if we can safely drop this ply
            # (Don't drop below target if we've already hit it)
            current_remaining = current_counts[angle] - dropped_counts[angle]
            target = target_counts.get(angle, 0)

            if current_remaining > target:
                # Safe to drop - still above target
                mask[drop_idx] = False
                dropped_counts[angle] += 1
                total_drops_needed -= 1
            elif total_drops_needed > 0 and all(
                current_counts[a] - dropped_counts[a] <= target_counts.get(a, 0)
                for a in [0, 90, 45, -45]
            ):
                # All angles are at or below target, but we MUST drop more
                # (edge case: target counts sum < panel target)
                # Drop anyway, preferring angles with smallest deficit
                mask[drop_idx] = False
                dropped_counts[angle] += 1
                total_drops_needed -= 1

        return mask


# ============================================================================
# HELPER FUNCTION FOR PROGRESSIVE AUTO-TAPER
# ============================================================================

def generate_progressive_targets(
    total_plies: int,
    num_panels: int,
    taper_factor: float = 0.5
) -> Dict[int, int]:
    """
    Generate automatic panel targets with progressive tapering.

    :param total_plies: Master laminate ply count
    :param num_panels: Number of panels
    :param taper_factor: How much to reduce (0.0 = no taper, 1.0 = 100% taper)
    :return: Dict {panel_idx: target_count}

    Example:
        >>> generate_progressive_targets(40, 5, 0.5)
        {0: 40, 1: 36, 2: 32, 3: 28, 4: 24, 5: 20}
        First panel has all 40, last panel has 50% (20)
    """
    targets = {}
    for i in range(num_panels):
        # Linear taper
        factor = 1.0 - (i / (num_panels - 1)) * taper_factor if num_panels > 1 else 1.0
        targets[i] = int(total_plies * factor)

    return targets
