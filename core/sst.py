import numpy as np
from numba import njit, int8, boolean
from core.dna import LaminateDNA

class SST:
    """
    Stacking Sequence Table (SST).
    Represents the entire wing structure topology.
    Centralizes the 'Guide Laminate' and manages ply drops for all panels.
    """
    def __init__(self, num_panels: int, guide_ply_count: int):
        self.num_panels = num_panels
        self.guide_ply_count = guide_ply_count

        # The Master Laminate (The superset of all plies)
        # Initialized to zeros, will be optimized by GA
        self.guide_stack = np.zeros(guide_ply_count, dtype=np.int8)

        # The Drop Masks (Which ply exists in which panel?)
        # shape: [num_panels, guide_ply_count]
        # True = Keep, False = Drop
        self.panel_masks = np.ones((num_panels, guide_ply_count), dtype=bool)

    def get_panel_stack(self, panel_idx: int) -> np.ndarray:
        """Returns the actual discrete stack for a specific panel."""
        mask = self.panel_masks[panel_idx]
        return self.guide_stack[mask]

    def set_drop_pattern(self, panel_idx: int, keep_indices: list):
        """Defines which plies are kept for a panel."""
        mask = np.zeros(self.guide_ply_count, dtype=bool)
        mask[keep_indices] = True
        self.panel_masks[panel_idx] = mask

    def generate_staggered_drop_mask(self, target_count: int) -> np.ndarray:
        """
        Generates a drop mask using 'Leaf-In' + 'Staggering' logic.
        Drops plies from the center outwards, ensuring spacing.
        """
        current = self.guide_ply_count
        to_drop = current - target_count

        if to_drop <= 0:
            return np.ones(current, dtype=bool)

        mask = np.ones(current, dtype=bool)

        # Indices candidates for dropping (from center to surface)
        # We only look at the first half (symmetry handled later)
        half = current // 2

        # Create a priority list: Start from center-1, go down to 1 (keep 0 surface)
        # e.g. for 50 plies: candidates = [24, 23, ..., 2, 1]
        candidates = list(range(half - 1, 0, -1))

        dropped_count = 0
        last_drop_idx = -999

        # Greedy Staggering Selection
        for idx in candidates:
            if dropped_count >= (to_drop // 2):
                break

            # Check Staggering (Spacing > 1)
            # We check distance against previously dropped indices
            # For this simple heuristic, just ensure we don't drop adjacent in this sweep
            if abs(idx - last_drop_idx) > 1:
                mask[idx] = False
                mask[current - 1 - idx] = False # Symmetry
                last_drop_idx = idx
                dropped_count += 1

        return mask

    def calculate_blending_score(self) -> float:
        """Calculates global blending quality."""
        # Placeholder for global score logic
        return 0.0

# --- JIT KERNELS FOR BLENDING ---

@njit(cache=True)
def calculate_drop_penalty(mask_a, mask_b, min_spacing=3):
    """
    Calculates the transition cost between two adjacent panels.
    High cost = Bad Blending (Clustered drops, too many drops).
    """
    # 1. Identify indices where status changes (Drop locations)
    # XOR gives positions where one has ply and other doesn't
    diff_mask = np.logical_xor(mask_a, mask_b)
    drop_indices = np.where(diff_mask)[0]

    if len(drop_indices) == 0:
        return 0.0

    cost = float(len(drop_indices)) * 1.0 # Base cost per drop

    # 2. Check Staggering (Clustering Penalty)
    # Are drops too close to each other?
    if len(drop_indices) > 1:
        for i in range(len(drop_indices) - 1):
            dist = drop_indices[i+1] - drop_indices[i]
            if dist < min_spacing:
                cost += 50.0 # Heavy penalty for clustered drops

    return cost
