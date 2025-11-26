"""
Topology generator for Master Ply architecture.

Converts a global priority vector into panel-specific drop masks while
guaranteeing subset relationships between panels (no floating plies).
"""
from typing import Dict

import numpy as np

from core.matrix_model import MasterSequence, PriorityVector


def generate_topology(
    master_seq: MasterSequence,
    priority_vec: PriorityVector,
    target_counts: Dict[int, int],
) -> np.ndarray:
    """
    Create panel drop masks from a master sequence and priority vector.

    Args:
        master_seq: MasterSequence containing ply angles (length sets Max_Plies)
        priority_vec: PriorityVector controlling drop order (same length as master_seq)
        target_counts: Dict of {panel_id: ply_count} defining panel thicknesses

    Returns:
        2D boolean mask of shape (num_panels, max_plies)
        mask[p, i] == True ⇒ ply i is kept in panel p
    """
    master_length = getattr(master_seq, "max_plies", len(master_seq))
    priority_length = getattr(priority_vec, "max_plies", len(priority_vec))

    if master_length != priority_length:
        raise ValueError(
            f"Length mismatch: master_seq={master_length}, "
            f"priority_vec={priority_length}"
        )

    if target_counts is None or len(target_counts) == 0:
        raise ValueError("target_counts must contain at least one panel entry.")

    max_plies = master_length
    counts = np.asarray(list(target_counts.values()), dtype=np.int64)

    if np.any(counts < 0):
        raise ValueError("Panel ply counts must be non-negative.")
    if np.any(counts > max_plies):
        raise ValueError("Panel ply counts cannot exceed master sequence length.")

    priorities = (
        priority_vec.values.copy()
        if hasattr(priority_vec, "values")
        else np.asarray(priority_vec, dtype=np.float64)
    )

    # Global ranking: lower rank = higher priority to keep
    # Stable sort guarantees deterministic subset behavior when priorities tie.
    ordering = np.argsort(-priorities, kind="stable")
    ranks = np.empty_like(ordering, dtype=np.int64)
    ranks[ordering] = np.arange(max_plies, dtype=np.int64)

    # Broadcast comparison builds all panel masks without Python loops.
    # A panel keeps every ply whose rank is below its target ply count.
    mask = ranks[None, :] < counts[:, None]
    return mask.astype(bool)
