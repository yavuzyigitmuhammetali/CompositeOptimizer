"""
Topology generator for Master Ply architecture.

Converts a global priority vector into panel-specific drop masks while
guaranteeing subset relationships between panels (no floating plies).

HPC OPTIMIZATION: LRU cache for topology generation to avoid redundant computation.
"""
from typing import Dict
from functools import lru_cache

import numpy as np

from core.matrix_model import MasterSequence, PriorityVector


@lru_cache(maxsize=1024)
def _generate_topology_cached(
    master_bytes: bytes,
    priority_bytes: bytes,
    panel_counts_tuple: tuple,
    max_plies: int
) -> bytes:
    """
    Internal cached topology generator.

    HPC: Cached version using hashable types (bytes, tuple).
    Returns topology mask as bytes for caching.
    """
    # Reconstruct arrays from bytes
    master_arr = np.frombuffer(master_bytes, dtype=np.int8)
    priority_arr = np.frombuffer(priority_bytes, dtype=np.float64)
    counts = np.array(panel_counts_tuple, dtype=np.int64)

    # Generate topology (core logic)
    ordering = np.argsort(-priority_arr, kind="stable")
    ranks = np.empty_like(ordering, dtype=np.int64)
    ranks[ordering] = np.arange(max_plies, dtype=np.int64)

    mask = ranks[None, :] < counts[:, None]
    return mask.astype(bool).tobytes()


def generate_topology(
    master_seq: MasterSequence,
    priority_vec: PriorityVector,
    target_counts: Dict[int, int],
) -> np.ndarray:
    """
    Create panel drop masks from a master sequence and priority vector.

    HPC OPTIMIZATION: Uses LRU cache to avoid redundant computations for
    duplicate individuals (common with elitism).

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

    # Extract numpy arrays
    master_arr = (
        master_seq.angles if hasattr(master_seq, "angles")
        else np.asarray(master_seq, dtype=np.int8)
    )
    priorities = (
        priority_vec.values if hasattr(priority_vec, "values")
        else np.asarray(priority_vec, dtype=np.float64)
    )

    # Convert to hashable types for caching
    master_bytes = master_arr.tobytes()
    priority_bytes = priorities.tobytes()
    panel_counts_tuple = tuple(counts.tolist())

    # Call cached version
    mask_bytes = _generate_topology_cached(
        master_bytes,
        priority_bytes,
        panel_counts_tuple,
        max_plies
    )

    # Reconstruct mask from bytes
    num_panels = len(counts)
    mask = np.frombuffer(mask_bytes, dtype=bool).reshape((num_panels, max_plies))
    return mask
