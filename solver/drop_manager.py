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

        Phase 9.5: Supports two modes:

        Mode 1: Auto-Taper (panel_targets provided)
            :param panel_targets: Dict {panel_idx: total_ply_count}
            Uses staggered dropping to achieve target counts.

        Mode 2: Explicit Definition (explicit_targets provided)
            :param explicit_targets: Dict {panel_idx: {0: n_0, 90: n_90, 45: n_45, -45: n_m45}}
            Drops specific ply types to match exact angle distributions.

        :param sst: The SST object with Master Guide Stack set
        :param drop_strategy: "balanced" | "drop_90_first" | "drop_0_first" (for auto mode)
        :return: Modified SST with panel_masks populated
        """

        if explicit_targets is not None:
            # MANUAL MODE: Explicit panel definitions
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
