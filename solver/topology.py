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
    max_plies: int,
    symmetry_mode: bool
) -> bytes:
    """
    Internal cached topology generator.

    HPC: Cached version using hashable types (bytes, tuple).
    Returns topology mask as bytes for caching.

    Phase 11 Update (Hemi-Helix):
    - Supports symmetry_mode for pair-wise dropping
    - In symmetric mode, drops entire symmetric pairs {i, N-1-i} simultaneously
    - Guarantees topological symmetry by construction
    """
    # Reconstruct arrays from bytes
    master_arr = np.frombuffer(master_bytes, dtype=np.int8)
    priority_arr = np.frombuffer(priority_bytes, dtype=np.float64)
    counts = np.array(panel_counts_tuple, dtype=np.int64)

    if symmetry_mode:
        # SYMMETRIC MODE: Pair-wise dropping
        # priority_arr represents half-vector (symmetric pair priorities)
        half_size = len(priority_arr)
        N = max_plies

        # Sort half-vector indices by priority (descending)
        ordering = np.argsort(-priority_arr, kind="stable")
        ranks = np.empty_like(ordering, dtype=np.int64)
        ranks[ordering] = np.arange(half_size, dtype=np.int64)

        # Build mask for each panel
        num_panels = len(counts)
        mask = np.zeros((num_panels, N), dtype=bool)

        for panel_idx, target_count in enumerate(counts):
            # Calculate how many pairs we need
            target_pairs = target_count // 2
            has_center = (N % 2 == 1) and (target_count % 2 == 1)

            # Identify top priority pairs
            if N % 2 == 0:
                # Even master: all elements in half-vector are pairs
                # Select top target_pairs
                keep_pair_mask = ranks < target_pairs
                # Map to full mask
                for half_idx, keep in enumerate(keep_pair_mask):
                    if keep:
                        mask[panel_idx, half_idx] = True
                        mask[panel_idx, N - 1 - half_idx] = True
            else:
                # Odd master: last element of half-vector is center (unpaired)
                center_idx = half_size - 1
                pair_ranks = ranks[:-1]  # Exclude center
                keep_pair_mask = pair_ranks < target_pairs

                # Map pairs to full mask
                for half_idx, keep in enumerate(keep_pair_mask):
                    if keep:
                        mask[panel_idx, half_idx] = True
                        mask[panel_idx, N - 1 - half_idx] = True

                # Handle center ply
                if has_center:
                    center_full_idx = N // 2
                    mask[panel_idx, center_full_idx] = True

        return mask.tobytes()
    else:
        # NON-SYMMETRIC MODE: Original logic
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

    Phase 11 Update (Hemi-Helix):
    - Supports symmetry_mode in PriorityVector for pair-wise dropping
    - In symmetric mode, drops entire symmetric pairs {i, N-1-i} simultaneously
    - Guarantees topological symmetry by construction

    Args:
        master_seq: MasterSequence containing ply angles (length sets Max_Plies)
        priority_vec: PriorityVector controlling drop order
                      - If symmetry_mode=False: full-length vector (same length as master_seq)
                      - If symmetry_mode=True: half-length vector representing symmetric pairs
        target_counts: Dict of {panel_id: ply_count} defining panel thicknesses

    Returns:
        2D boolean mask of shape (num_panels, max_plies)
        mask[p, i] == True ⇒ ply i is kept in panel p
    """
    # Get master length (try max_plies property first, then len())
    if hasattr(master_seq, "max_plies"):
        master_length = master_seq.max_plies
    else:
        master_length = len(master_seq)

    # Get priority length (try max_plies property first, then len())
    if hasattr(priority_vec, "max_plies"):
        priority_length = priority_vec.max_plies
    else:
        priority_length = len(priority_vec)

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

    # Detect symmetry mode
    symmetry_mode = getattr(priority_vec, "symmetry_mode", False)

    # Extract numpy arrays
    master_arr = (
        master_seq.angles if hasattr(master_seq, "angles")
        else np.asarray(master_seq, dtype=np.int8)
    )

    # Get priority array (expand if in symmetry mode)
    if symmetry_mode and hasattr(priority_vec, "expand"):
        # In symmetry mode, priority_vec.values is half-size
        # We pass the half-size array to the cached function
        priorities = priority_vec.values
    elif hasattr(priority_vec, "values"):
        priorities = priority_vec.values
    else:
        priorities = np.asarray(priority_vec, dtype=np.float64)

    # Validation: In symmetry mode, check that target counts are even
    if symmetry_mode:
        odd_counts = counts[counts % 2 != 0]
        if len(odd_counts) > 0 and max_plies % 2 == 0:
            # Even master with odd target counts is problematic
            raise ValueError(
                f"In symmetry mode with even master ({max_plies} plies), "
                f"all target counts must be even. Found odd counts: {odd_counts.tolist()}"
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
        max_plies,
        symmetry_mode
    )

    # Reconstruct mask from bytes
    num_panels = len(counts)
    mask = np.frombuffer(mask_bytes, dtype=bool).reshape((num_panels, max_plies))
    return mask
