"""
Vectorized fitness evaluation for the Master Ply architecture.

Implements the shift-and-compact strategy to transform drop masks into
physical stacks without Python loops over panels.
"""
from typing import Literal, Tuple, Dict

import numpy as np

ALLOWED_ANGLES = np.array([0, 90, 45, -45], dtype=np.int8)


def _compact_panels(mask: np.ndarray, master_angles: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Push dropped plies to the end of each panel row and cluster kept plies.
    """
    master_arr = np.asarray(master_angles, dtype=np.int8)
    mask_arr = np.asarray(mask, dtype=bool)

    if master_arr.ndim != 1:
        raise ValueError(f"master_angles must be 1D, got {master_arr.shape}")
    if mask_arr.ndim != 2:
        raise ValueError(f"mask must be 2D, got {mask_arr.shape}")
    if mask_arr.shape[1] != master_arr.shape[0]:
        raise ValueError(
            f"mask width {mask_arr.shape[1]} does not match master length {master_arr.shape[0]}"
        )
    if not np.isin(master_arr, ALLOWED_ANGLES).all():
        raise ValueError("master_angles must contain only 0, 90, 45, or -45.")

    counts = mask_arr.sum(axis=1)

    # Stable sort so equal-priority plies keep original order
    sort_idx = np.argsort(~mask_arr, axis=1, kind="stable")
    broadcast_master = np.broadcast_to(master_arr, mask_arr.shape)
    compacted = np.take_along_axis(broadcast_master, sort_idx, axis=1)

    valid_mask = np.arange(master_arr.shape[0])[None, :] < counts[:, None]
    return compacted, valid_mask, counts


def _contiguity_overage(compacted: np.ndarray, valid_mask: np.ndarray, max_contiguity: int) -> np.ndarray:
    """
    Compute how many plies exceed the contiguity limit per panel.
    """
    n_panels, width = compacted.shape
    run_lengths = np.ones_like(compacted, dtype=np.int16)
    run_lengths[:, 0] = valid_mask[:, 0].astype(np.int16)

    for col in range(1, width):
        same_as_prev = (
            (compacted[:, col] == compacted[:, col - 1])
            & valid_mask[:, col]
            & valid_mask[:, col - 1]
        )
        run_lengths[:, col] = np.where(same_as_prev, run_lengths[:, col - 1] + 1, 1)
        run_lengths[:, col] *= valid_mask[:, col].astype(np.int16)

    max_run = run_lengths.max(axis=1)
    return np.clip(max_run - max_contiguity, 0, None)


def _disorientation_violations(
    compacted: np.ndarray,
    valid_mask: np.ndarray,
    disorientation_limit: int,
) -> np.ndarray:
    """
    Count disorientation jumps greater than the limit for each panel.
    """
    deltas = np.abs(compacted[:, 1:].astype(np.int16) - compacted[:, :-1].astype(np.int16))
    valid_pairs = valid_mask[:, 1:] & valid_mask[:, :-1]
    violations = (deltas > disorientation_limit) & valid_pairs
    return violations.sum(axis=1).astype(np.int64)


def evaluate_vectorized(
    mask: np.ndarray,
    master_angles: np.ndarray,
    *,
    max_contiguity: int = 3,
    disorientation_limit: int = 45,
    contiguity_weight: float = 5.0,
    disorientation_weight: float = 1.0,
    aggregation: Literal["worst", "mean", "sum"] = "worst",
) -> Tuple[float, Dict[str, np.ndarray]]:
    """
    Vectorized weakest-link fitness.

    Steps:
        1) Compact each panel so kept plies are contiguous.
        2) Evaluate disorientation and contiguity on the compacted stacks.
        3) Aggregate penalties into a single fitness score.

    Returns:
        (fitness, detail_dict)
    """
    compacted, valid_mask, counts = _compact_panels(mask, master_angles)

    contig_over = _contiguity_overage(compacted, valid_mask, max_contiguity)
    disor_viol = _disorientation_violations(compacted, valid_mask, disorientation_limit)

    panel_penalty = contiguity_weight * contig_over + disorientation_weight * disor_viol

    if aggregation == "mean":
        total_penalty = panel_penalty.mean()
    elif aggregation == "sum":
        total_penalty = panel_penalty.sum()
    else:
        total_penalty = panel_penalty.max()  # weakest link

    fitness = 1.0 / (1.0 + float(total_penalty))
    return fitness, {
        "panel_penalty": panel_penalty,
        "contiguity_overage": contig_over,
        "disorientation_violations": disor_viol,
        "panel_counts": counts,
    }
