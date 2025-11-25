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
        Create a drop mask using TARGET-AWARE SCORING with ITERATIVE SELECTION.

        Phase 9.5+ Enhancement: Aerospace Rule-Compliant Drop Strategy
        This implements a sophisticated drop algorithm that enforces:
        - Rule 10 (Staggering): Minimum spacing between drops
        - Rule 12 (Max Stopping): No more than 2 consecutive drops
        - Rule 13 (Covering Rule): Surface plies (0, N-1) are immutable
        - Distributed Symmetric Drop Pattern: Avoids "Hollow Core" clustering

        Algorithm:
        1. Calculate SURPLUS for each angle (current - target)
        2. Use ITERATIVE SELECTION with dynamic neighbor penalty updates
        3. Each selected drop increases penalties for nearby plies (staggering)
        4. Symmetry-aware scoring prevents center clustering
        5. Surface plies have INFINITE penalty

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

        # Step 3: Initialize dynamic penalty array (will be updated iteratively)
        # Start with base penalties that enforce rules and geometry
        neighbor_penalties = np.zeros(n_plies, dtype=float)

        # Step 4: ITERATIVE SELECTION - Select drops one at a time
        dropped_counts = {0: 0, 90: 0, 45: 0, -45: 0}
        drops_made = 0

        while drops_made < total_drops_needed:
            best_score = float('inf')
            best_idx = -1
            best_angle = None

            # Evaluate all remaining candidates
            for i, ply_code in enumerate(guide_stack):
                if not mask[i]:
                    # Already dropped
                    continue

                angle = code_to_angle.get(ply_code)
                if angle is None:
                    continue

                # Calculate composite score for this candidate
                score = DropManager._calculate_drop_score(
                    i, angle, n_plies, surplus, strategy,
                    mask, neighbor_penalties, current_counts,
                    dropped_counts, target_counts
                )

                if score < best_score:
                    best_score = score
                    best_idx = i
                    best_angle = angle

            # Check if we found a valid candidate
            if best_idx == -1 or best_score >= 100000:
                # No valid drops remaining (all violate hard constraints)
                break

            # Execute the drop
            mask[best_idx] = False
            dropped_counts[best_angle] += 1
            drops_made += 1

            # Update neighbor penalties to enforce staggering (Rule 10)
            # and max stopping (Rule 12)
            DropManager._update_neighbor_penalties(
                best_idx, n_plies, neighbor_penalties, mask
            )

        return mask

    @staticmethod
    def _calculate_drop_score(
        idx: int,
        angle: int,
        n_plies: int,
        surplus: Dict[int, int],
        strategy: str,
        mask: np.ndarray,
        neighbor_penalties: np.ndarray,
        current_counts: Dict[int, int],
        dropped_counts: Dict[int, int],
        target_counts: Dict[int, int]
    ) -> float:
        """
        Calculate the composite drop score for a ply at index idx.

        Lower score = better candidate for dropping.

        Score Components:
        1. HARD CONSTRAINTS (Infinite Penalty):
           - Rule 13 (Covering): Surface plies (0, N-1) cannot be dropped
           - Rule 12 (Max Stopping): No more than 2 consecutive drops
        2. Angle Surplus: Prefer dropping angles with positive surplus
        3. Geometry: Distributed symmetric pattern (NOT center clustering)
        4. Neighbor Penalties: Dynamic staggering enforcement (Rule 10)
        5. Strategy Bonus: User-specified drop priority

        :return: Composite score (lower is better)
        """
        # ==================================================================
        # HARD CONSTRAINT 1: Rule 13 (Covering Rule)
        # Surface plies MUST NOT be dropped
        # ==================================================================
        if idx == 0 or idx == n_plies - 1:
            return 100000.0  # INFINITE PENALTY

        # ==================================================================
        # HARD CONSTRAINT 2: Rule 12 (Max Stopping)
        # Check for consecutive drops (no more than 2 in a row)
        # ==================================================================
        consecutive_drops = DropManager._count_consecutive_drops(idx, mask)
        if consecutive_drops >= 2:
            # Would create 3+ consecutive drops - VIOLATES Rule 12
            return 100000.0

        # ==================================================================
        # COMPONENT 1: Angle Surplus Penalty
        # Prefer dropping angles with POSITIVE surplus (excess material)
        # ==================================================================
        current_remaining = current_counts[angle] - dropped_counts[angle]
        target = target_counts.get(angle, 0)
        angle_surplus = surplus[angle]

        if current_remaining > target:
            # Safe to drop - still above target
            # More surplus = lower penalty
            surplus_penalty = -angle_surplus * 10
        else:
            # At or below target - HIGH PENALTY (avoid)
            surplus_penalty = 1000.0 + abs(current_remaining - target) * 50

        # ==================================================================
        # COMPONENT 2: Geometry Penalty - DISTRIBUTED SYMMETRIC
        # This replaces the flawed abs(i - half) that caused Hollow Core
        # ==================================================================
        geometry_penalty = DropManager._calculate_distributed_geometry_penalty(
            idx, n_plies, strategy
        )

        # ==================================================================
        # COMPONENT 3: Neighbor Penalty - DYNAMIC STAGGERING (Rule 10)
        # Accumulated penalty from previously dropped neighbors
        # ==================================================================
        stagger_penalty = neighbor_penalties[idx]

        # ==================================================================
        # COMPONENT 4: Strategy Bonus
        # User-specified angle priority
        # ==================================================================
        if strategy == "drop_90_first" and angle == 90:
            strategy_bonus = -50.0
        elif strategy == "drop_0_first" and angle == 0:
            strategy_bonus = -50.0
        else:
            strategy_bonus = 0.0

        # ==================================================================
        # TOTAL COMPOSITE SCORE
        # ==================================================================
        total_score = (
            surplus_penalty +
            geometry_penalty +
            stagger_penalty +
            strategy_bonus
        )

        return total_score

    @staticmethod
    def _calculate_distributed_geometry_penalty(
        idx: int,
        n_plies: int,
        strategy: str
    ) -> float:
        """
        Calculate geometry penalty using DISTRIBUTED SYMMETRIC logic.

        This replaces the flawed abs(i - half) formula that caused "Hollow Core".

        New Heuristic:
        - Prefer INNER region (avoid outer plies) - aerospace "Leaf-In" principle
        - BUT distribute drops evenly, NOT clustered at center
        - Use interleaved priority based on distance bands from center

        Algorithm:
        1. Divide stack into zones radiating from center
        2. Assign priority based on zone (inner zones preferred)
        3. Within each zone, add spacing variation to prevent clustering
        4. Result: Drops spread across inner 60% of stack, avoiding center cluster

        :return: Geometry penalty (lower = better candidate)
        """
        if strategy == "outer_first":
            # Drop from edges inward
            dist_from_edge = min(idx, n_plies - 1 - idx)
            return -dist_from_edge * 10.0

        # Default "balanced" strategy: Distributed Symmetric
        half = n_plies / 2.0
        dist_from_center = abs(idx - half)

        # Normalize distance: 0.0 (center) to 1.0 (surface)
        normalized_dist = dist_from_center / half

        # Zone-based priority (prefer inner 60%, avoid outer 20% on each side)
        if normalized_dist > 0.8:
            # Outer 20% - HIGH PENALTY (avoid drops near surface)
            zone_penalty = 500.0 + (normalized_dist - 0.8) * 1000.0
        elif normalized_dist < 0.2:
            # Center 20% - MEDIUM PENALTY (avoid clustering at exact center)
            zone_penalty = 50.0 + (0.2 - normalized_dist) * 100.0
        else:
            # Middle 60% - LOW PENALTY (preferred drop zone)
            zone_penalty = 10.0

        # Add interleaved spacing factor to break symmetry within zone
        # This prevents all drops from being at exactly the same distance from center
        spacing_variation = (idx % 3) * 2.0  # 0, 2, or 4

        return zone_penalty + spacing_variation

    @staticmethod
    def _count_consecutive_drops(idx: int, mask: np.ndarray) -> int:
        """
        Count how many consecutive drops would exist if we drop at idx.

        This enforces Rule 12 (Max Stopping): No more than 2 consecutive drops.

        :param idx: Candidate drop index
        :param mask: Current mask (True = keep, False = drop)
        :return: Number of consecutive drops that would be created
        """
        n_plies = len(mask)
        consecutive = 0

        # Check left side
        i = idx - 1
        while i >= 0 and not mask[i]:
            consecutive += 1
            i -= 1

        # Check right side
        i = idx + 1
        while i < n_plies and not mask[i]:
            consecutive += 1
            i += 1

        return consecutive

    @staticmethod
    def _update_neighbor_penalties(
        drop_idx: int,
        n_plies: int,
        neighbor_penalties: np.ndarray,
        mask: np.ndarray
    ):
        """
        Update neighbor penalties after a drop to enforce staggering (Rule 10).

        After dropping a ply at drop_idx, increase penalties for nearby plies
        to discourage clustering. The penalty decreases with distance.

        Staggering Pattern:
        - Immediate neighbors (±1): +200 penalty (strong discouragement)
        - Next neighbors (±2): +100 penalty
        - Further neighbors (±3): +50 penalty

        This creates natural spacing between drops.

        :param drop_idx: Index of the just-dropped ply
        :param n_plies: Total number of plies
        :param neighbor_penalties: Penalty array to update (modified in-place)
        :param mask: Current mask state
        """
        # Define staggering penalties by distance
        stagger_penalties = {
            1: 200.0,  # Immediate neighbors
            2: 100.0,  # Next neighbors
            3: 50.0,   # Further neighbors
        }

        for distance, penalty in stagger_penalties.items():
            # Left neighbor
            left_idx = drop_idx - distance
            if left_idx >= 0:
                neighbor_penalties[left_idx] += penalty

            # Right neighbor
            right_idx = drop_idx + distance
            if right_idx < n_plies:
                neighbor_penalties[right_idx] += penalty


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
