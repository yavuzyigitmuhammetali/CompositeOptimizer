"""
Vectorized fitness evaluation for the Master Ply architecture.

Implements the shift-and-compact strategy to transform drop masks into
physical stacks without Python loops over panels.

HPC OPTIMIZATION: Numba JIT compilation for performance-critical kernels.
"""
from typing import Literal, Tuple, Dict, Optional

import numpy as np
from numba import njit, prange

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


@njit(cache=True)
def _disorientation_violations(
    compacted: np.ndarray,
    valid_mask: np.ndarray,
    disorientation_limit: int,
) -> np.ndarray:
    """
    Count disorientation jumps greater than the limit for each panel.

    HPC: JIT-compiled for ~10x speedup.
    """
    deltas = np.abs(compacted[:, 1:].astype(np.int16) - compacted[:, :-1].astype(np.int16))
    valid_pairs = valid_mask[:, 1:] & valid_mask[:, :-1]
    violations = (deltas > disorientation_limit) & valid_pairs
    return violations.sum(axis=1).astype(np.int64)


@njit(cache=True)
def _balance_penalty(compacted: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """
    Compute |+45 - -45| count difference per panel.

    HPC: JIT-compiled for ~10x speedup.
    """
    p45 = ((compacted == 45) & valid_mask).sum(axis=1)
    m45 = ((compacted == -45) & valid_mask).sum(axis=1)
    return np.abs(p45 - m45).astype(np.float64)


@njit(cache=True)
def _ten_percent_penalty(
    compacted: np.ndarray,
    valid_mask: np.ndarray,
    counts: np.ndarray,
    min_fraction: float,
) -> np.ndarray:
    """
    10% rule penalty per panel based on total kept plies.

    HPC: JIT-compiled for ~10x speedup.
    """
    total_valid = counts.astype(np.float64)
    min_required = np.ceil(total_valid * float(min_fraction))

    penalties = np.zeros_like(total_valid, dtype=np.float64)
    for angle in (0, 90, 45, -45):
        angle_count = ((compacted == angle) & valid_mask).sum(axis=1).astype(np.float64)
        shortfall = np.clip(min_required - angle_count, 0.0, None)
        penalties += shortfall
    return penalties


@njit(cache=True)
def _grouping_penalty(compacted: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """
    Compute ±45° pairing penalty: +45° and -45° plies should be adjacent.

    HPC: JIT-compiled for ~10x speedup.

    Logic:
    - For each panel, identify +45° and -45° plies
    - Count unpaired plies (plies not adjacent to their complement)
    - Uses vectorized bitwise operations for efficiency

    Args:
        compacted: (num_panels, max_plies) int8 array of angles
        valid_mask: (num_panels, max_plies) bool array

    Returns:
        np.ndarray: (num_panels,) unpaired count per panel

    Algorithm:
    1. Create masks for +45° and -45° plies
    2. Shift masks left/right to check neighbors
    3. Count positions where +45° has no adjacent -45° (and vice versa)

    Vectorization: No loops over panels
    """
    n_panels, width = compacted.shape

    # Identify ±45° plies
    is_p45 = (compacted == 45) & valid_mask  # shape: (n_panels, width)
    is_m45 = (compacted == -45) & valid_mask

    # Shift masks to check left/right neighbors
    # Pad with False on boundaries
    has_m45_left = np.zeros_like(is_m45)
    has_m45_right = np.zeros_like(is_m45)
    has_p45_left = np.zeros_like(is_p45)
    has_p45_right = np.zeros_like(is_p45)

    if width > 1:
        has_m45_left[:, 1:] = is_m45[:, :-1]  # shift right
        has_m45_right[:, :-1] = is_m45[:, 1:]  # shift left
        has_p45_left[:, 1:] = is_p45[:, :-1]
        has_p45_right[:, :-1] = is_p45[:, 1:]

    # Check if each +45° has at least one adjacent -45°
    p45_paired = is_p45 & (has_m45_left | has_m45_right)
    p45_unpaired = is_p45 & ~p45_paired

    # Check if each -45° has at least one adjacent +45°
    m45_paired = is_m45 & (has_p45_left | has_p45_right)
    m45_unpaired = is_m45 & ~m45_paired

    # Total unpaired count per panel
    unpaired = (p45_unpaired.sum(axis=1) + m45_unpaired.sum(axis=1))

    return unpaired.astype(np.float64)


@njit(cache=True)
def _staggering_penalty(mask: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """
    Compute drop clustering penalty: drops should be distributed, not clumped.

    HPC: JIT-compiled with explicit loops (faster than np.convolve in Numba).

    REFINEMENT (Phase 11 - Rule Compliance Fix):
    Fixed "false positive" staggering on thin panels. We now identify the
    "active region" (up to the last kept ply) and ignore trailing drop blocks
    that simply represent the thickness reduction at the end of the stack.

    Logic:
    - Identify "active region" (index of last kept ply)
    - Only scan sliding window within this active region
    - Penalize regions where drops are concentrated

    Args:
        mask: (num_panels, max_plies) bool array (True = kept, False = dropped)
        counts: (num_panels,) int array of kept plies per panel

    Returns:
        np.ndarray: (num_panels,) clustering penalty
    """
    n_panels, width = mask.shape
    window_size = 3
    penalties = np.zeros(n_panels, dtype=np.float64)

    if width < window_size:
        return penalties

    # Manual sliding window (Numba-friendly)
    for panel_idx in range(n_panels):
        # Find last kept ply to define "active region"
        last_kept = -1
        for k in range(width - 1, -1, -1):
            if mask[panel_idx, k]:
                last_kept = k
                break
        
        # If no plies kept (empty panel), no staggering penalty
        if last_kept < 0:
            continue

        # Effective width is up to the last kept ply + 1 (to include it)
        # We want to scan windows that fall within the "start" to "last_kept" range.
        # Any window starting after `last_kept - window_size + 1` would include
        # trailing drops, which we want to ignore.
        
        limit = last_kept + 1
        
        if limit < window_size:
            continue

        for i in range(limit - window_size + 1):
            # Count drops in window [i, i+window_size)
            drop_count = 0
            for j in range(window_size):
                if not mask[panel_idx, i + j]:  # dropped (mask=False)
                    drop_count += 1

            # Penalize windows with > 1 drop using quadratic penalty
            if drop_count > 1:
                excess = drop_count - 1
                penalties[panel_idx] += float(excess * excess)

    return penalties


@njit(cache=True)
def _damtol_penalty(compacted: np.ndarray, valid_mask: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """
    Damage Tolerance (Hard Rule): Surface plies must NOT be 0°.

    HPC: JIT-compiled for performance.

    Logic:
    - Top ply (physical index 0) must not be 0°
    - Bottom ply (physical index count-1) must not be 0°
    - Penalty: 1.0 per violation

    Args:
        compacted: (num_panels, max_plies) int8 array of angles
        valid_mask: (num_panels, max_plies) bool array
        counts: (num_panels,) int array of kept plies per panel

    Returns:
        np.ndarray: (num_panels,) violation count (0.0 or 1.0 or 2.0)
    """
    n_panels = compacted.shape[0]
    penalties = np.zeros(n_panels, dtype=np.float64)

    for panel_idx in range(n_panels):
        panel_count = counts[panel_idx]

        if panel_count == 0:
            continue  # Empty panel, no surface plies to check

        # Check top ply (index 0)
        if compacted[panel_idx, 0] == 0:
            penalties[panel_idx] += 1.0

        # Check bottom ply (index count-1)
        bottom_idx = panel_count - 1
        if compacted[panel_idx, bottom_idx] == 0:
            penalties[panel_idx] += 1.0

    return penalties


@njit(cache=True)
def _covering_penalty(mask: np.ndarray) -> np.ndarray:
    """
    Covering Rule (Hard Rule): Surface plies of master sequence must be kept in ALL panels.

    HPC: JIT-compiled for performance.

    Logic:
    - Master sequence index 0 (outermost) must be kept (mask=True) in all panels
    - Master sequence index N-1 (outermost) must be kept (mask=True) in all panels
    - Penalty: 1.0 per violation

    Args:
        mask: (num_panels, max_plies) bool array (True = kept, False = dropped)

    Returns:
        np.ndarray: (num_panels,) violation count (0.0, 1.0, or 2.0)
    """
    n_panels, width = mask.shape
    penalties = np.zeros(n_panels, dtype=np.float64)

    if width == 0:
        return penalties

    for panel_idx in range(n_panels):
        # Check if first master ply is dropped
        if not mask[panel_idx, 0]:
            penalties[panel_idx] += 1.0

        # Check if last master ply is dropped
        if not mask[panel_idx, width - 1]:
            penalties[panel_idx] += 1.0

    return penalties


@njit(cache=True)
def _delta_n_penalty(counts: np.ndarray, delta_n_limit: int) -> np.ndarray:
    """
    Delta-N Rule (Hard Rule): Thickness difference between adjacent panels must not exceed limit.

    HPC: JIT-compiled for performance.

    Logic:
    - For each adjacent panel pair, |count[i+1] - count[i]| <= delta_n_limit
    - Penalty: sum(excess) where excess = max(0, diff - limit)

    Args:
        counts: (num_panels,) int array of ply counts per panel
        delta_n_limit: Maximum allowed thickness difference (default 4)

    Returns:
        np.ndarray: (num_panels-1,) penalty per panel transition
    """
    n_panels = len(counts)

    if n_panels <= 1:
        return np.zeros(0, dtype=np.float64)

    penalties = np.zeros(n_panels - 1, dtype=np.float64)

    for i in range(n_panels - 1):
        diff = abs(counts[i + 1] - counts[i])
        if diff > delta_n_limit:
            penalties[i] = float(diff - delta_n_limit)

    return penalties


@njit(cache=True)
def _target_count_penalty(
    compacted: np.ndarray,
    valid_mask: np.ndarray,
    target_counts_tensor: np.ndarray,
) -> np.ndarray:
    """
    Compute per-panel angle target deviation penalty.

    HPC: JIT-compiled with explicit loops (Numba-friendly, ~10x speedup).

    CRITICAL: Targets with value -1 are IGNORED (free/unconstrained).
    Only calculates penalty for targets >= 0.

    Logic:
    - For each panel, count actual angles: [0°, 90°, +45°, -45°]
    - Compare to target_counts_tensor[panel, angle_idx]
    - Penalty = sum((Actual - Target)^2) for targets >= 0 only

    Args:
        compacted: (num_panels, max_plies) int8 array of angles
        valid_mask: (num_panels, max_plies) bool array
        target_counts_tensor: (num_panels, 4) int array
            Column order: [0°, 90°, +45°, -45°]
            -1 = IGNORE (no constraint)
            >= 0 = target count

    Returns:
        np.ndarray: (num_panels,) squared error per panel
    """
    n_panels, width = compacted.shape
    angles = np.array([0, 90, 45, -45], dtype=np.int8)
    squared_errors = np.zeros(n_panels, dtype=np.float64)

    # Manual counting for Numba compatibility
    for panel_idx in range(n_panels):
        # Count each angle type in this panel
        for angle_idx in range(4):
            angle_val = angles[angle_idx]
            target = target_counts_tensor[panel_idx, angle_idx]

            # Skip if target is -1 (IGNORE)
            if target < 0:
                continue

            # Count actual occurrences
            actual = 0
            for ply_idx in range(width):
                if valid_mask[panel_idx, ply_idx] and compacted[panel_idx, ply_idx] == angle_val:
                    actual += 1

            # Squared deviation
            deviation = actual - target
            squared_errors[panel_idx] += float(deviation * deviation)

    return squared_errors


def build_target_tensor(
    master_target_counts: Dict[int, int],
    panel_ply_counts: Dict[int, int],
    strategy: str = "proportional"
) -> np.ndarray:
    """
    Build per-panel target tensor from master targets.

    CRITICAL: 0 or missing targets mean "IGNORE/FREE" (no constraint).
    These are represented as -1 in the tensor (sentinel value).

    Args:
        master_target_counts: {0: 12, 90: 12, 45: 8, -45: 8}
                             0 or missing = FREE (no constraint)
        panel_ply_counts: {0: 40, 1: 32, 2: 24}
        strategy: "proportional" | "uniform"

    Returns:
        np.ndarray: shape (num_panels, 4), dtype=int64
                   -1 = IGNORE (free, no constraint)
                   >= 0 = target count

    Strategies:
    - proportional: Scale targets by panel_plies / master_plies
    - uniform: Same targets for all panels (ignore ply counts)
    """
    angles = [0, 90, 45, -45]
    master_total = sum(master_target_counts.values())
    num_panels = len(panel_ply_counts)

    # Initialize with -1 (IGNORE sentinel)
    tensor = np.full((num_panels, 4), -1, dtype=np.int64)

    for panel_idx, panel_plies in enumerate(panel_ply_counts.values()):
        if strategy == "proportional":
            scale = panel_plies / master_total if master_total > 0 else 1.0
        else:
            scale = 1.0

        for angle_idx, angle in enumerate(angles):
            target = master_target_counts.get(angle, 0)

            # CRITICAL FIX: 0 means "ignore/free", not "target exactly 0"
            if target == 0:
                tensor[panel_idx, angle_idx] = -1  # IGNORE
            else:
                scaled = int(np.round(target * scale))
                tensor[panel_idx, angle_idx] = scaled

    return tensor


def _master_symmetry_penalty(master_angles: np.ndarray) -> float:
    """
    DEPRECATED: Only checks master sequence, not physical panels.

    See _panel_symmetry_penalty for correct implementation.
    """
    n = master_angles.shape[0]
    if n == 0:
        return 0.0
    half = n // 2
    front = master_angles[:half]
    back = master_angles[-half:][::-1]
    mismatches = (front != back).sum()
    return float(mismatches)


@njit(cache=True)
def _panel_symmetry_penalty(compacted: np.ndarray, valid_mask: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """
    CRITICAL FIX: Check physical panel symmetry, not just master sequence.

    HPC: JIT-compiled for performance.

    A panel is symmetric if stack[i] == stack[L-1-i] for all valid plies.
    Even if the master sequence is symmetric, asymmetric drops can break symmetry.

    Example Bug Case:
        Master: [0, 45, -45, 90, 90, -45, 45, 0] (symmetric)
        Drop index 1 (45°) → Panel: [0, -45, 90, 90, -45, 45, 0] (ASYMMETRIC!)

    Args:
        compacted: (num_panels, max_plies) int8 array of angles
        valid_mask: (num_panels, max_plies) bool array (True = valid ply)
        counts: (num_panels,) int array of valid ply counts per panel

    Returns:
        np.ndarray: (num_panels,) mismatch count per panel
    """
    n_panels = compacted.shape[0]
    penalties = np.zeros(n_panels, dtype=np.float64)

    for panel_idx in range(n_panels):
        panel_length = counts[panel_idx]

        if panel_length == 0:
            continue  # Empty panel, trivially symmetric

        # Check symmetry: compare ply i with ply (L-1-i)
        half_length = panel_length // 2
        mismatches = 0

        for i in range(half_length):
            mirror_idx = panel_length - 1 - i
            if compacted[panel_idx, i] != compacted[panel_idx, mirror_idx]:
                mismatches += 1

        penalties[panel_idx] = float(mismatches)

    return penalties


def evaluate_vectorized(
    mask: np.ndarray,
    master_angles: np.ndarray,
    *,
    target_counts_tensor: Optional[np.ndarray] = None,
    max_contiguity: int = 3,
    disorientation_limit: int = 45,
    ten_percent_fraction: float = 0.10,
    config_array: Optional[np.ndarray] = None,
    aggregation: Literal["worst", "mean", "sum"] = "worst",
) -> Tuple[float, float, Dict[str, np.ndarray]]:
    """
    Vectorized fitness evaluation with lexicographic penalty separation.

    NEW BEHAVIOR (Breaking Change):
    - Returns TWO scalars: (hard_score, soft_score)
    - Caller must combine using Big-M: fitness = 1.0 / (1.0 + hard * 1e9 + soft)

    Hard Penalties (cannot be violated):
    - Symmetry, Balance, 10%, Disorientation, Contiguity, Target Counts
    - Damage Tolerance (DamTol), Covering, Delta-N

    Soft Penalties (preferences):
    - Grouping, Staggering

    Args:
        mask: (num_panels, max_plies) boolean drop mask
        master_angles: (max_plies,) int8 master sequence
        target_counts_tensor: (num_panels, 4) int64, per-panel angle targets
            If None, disables target count penalty
        max_contiguity: Max consecutive plies of same angle
        disorientation_limit: Max angle jump (degrees)
        ten_percent_fraction: Min fraction per angle
        config_array: (11,) float64 weight array from SolverConfiguration.to_array()
            If None, uses default hard/soft split
        aggregation: How to combine panel penalties

    Returns:
        hard_score: float, sum of all hard penalties
        soft_score: float, sum of all soft penalties
        details: dict of per-penalty arrays for debugging

    Example:
        hard, soft, details = evaluate_vectorized(mask, angles, targets)
        combined_fitness = 1.0 / (1.0 + hard * 1e9 + soft)
    """
    # Step 1: Compact panels
    compacted, valid_mask, counts = _compact_panels(mask, master_angles)
    n_panels = compacted.shape[0]

    # Step 2: Default weights (if config_array not provided)
    if config_array is None:
        # Hard: 1.0, Soft: 1.0 (caller will apply Big-M)
        w_sym, w_bal, w_10p, w_dis, w_con, w_tgt, w_grp, w_stg = [1.0] * 8
        w_dam, w_cov, w_del = [1.0] * 3  # New hard rules
    else:
        # Extract from config array
        from core.matrix_model import SolverConfiguration as SC
        w_sym = config_array[SC.IDX_SYMMETRY]
        w_bal = config_array[SC.IDX_BALANCE]
        w_10p = config_array[SC.IDX_TEN_PERCENT]
        w_dis = config_array[SC.IDX_DISORIENTATION]
        w_con = config_array[SC.IDX_CONTIGUITY]
        w_tgt = config_array[SC.IDX_TARGET_COUNTS]
        w_grp = config_array[SC.IDX_GROUPING]
        w_stg = config_array[SC.IDX_STAGGERING]
        w_dam = config_array[SC.IDX_DAMTOL]
        w_cov = config_array[SC.IDX_COVERING]
        w_del = config_array[SC.IDX_DELTAN]

    # Step 3: Compute all penalties
    # HARD PENALTIES
    # CRITICAL FIX: Check physical panel symmetry, not just master
    sym_pen = _panel_symmetry_penalty(compacted, valid_mask, counts)
    bal_pen = _balance_penalty(compacted, valid_mask)
    ten_pen = _ten_percent_penalty(compacted, valid_mask, counts, ten_percent_fraction)
    dis_viol = _disorientation_violations(compacted, valid_mask, disorientation_limit)
    con_over = _contiguity_overage(compacted, valid_mask, max_contiguity)

    if target_counts_tensor is not None:
        tgt_pen = _target_count_penalty(compacted, valid_mask, target_counts_tensor)
    else:
        tgt_pen = np.zeros(n_panels, dtype=np.float64)

    # NEW HARD PENALTIES (Phase 11 - Rule Compliance Sprint)
    dam_pen = _damtol_penalty(compacted, valid_mask, counts)
    cov_pen = _covering_penalty(mask)
    del_pen = _delta_n_penalty(counts, delta_n_limit=4)

    # SOFT PENALTIES
    grp_pen = _grouping_penalty(compacted, valid_mask)
    stg_pen = _staggering_penalty(mask, counts)

    # Step 4: Aggregate panel-level penalties
    # Symmetry is global (scalar)
    # Others are per-panel (need aggregation)
    if aggregation == "mean":
        agg_func = np.mean
    elif aggregation == "sum":
        agg_func = np.sum
    else:  # "worst"
        agg_func = np.max

    # Combine panel penalties (all are now per-panel arrays)
    hard_panel = (
        w_sym * sym_pen +
        w_bal * bal_pen +
        w_10p * ten_pen +
        w_dis * dis_viol +
        w_con * con_over +
        w_tgt * tgt_pen +
        w_dam * dam_pen +
        w_cov * cov_pen
    )

    soft_panel = (
        w_grp * grp_pen +
        w_stg * stg_pen
    )

    # Aggregate (symmetry now included in hard_panel)
    hard_score = float(agg_func(hard_panel))
    soft_score = float(agg_func(soft_panel))

    # Delta-N is a global penalty (panel-transition level, not per-panel)
    # Add it directly to hard_score as a scalar
    if len(del_pen) > 0:
        hard_score += float(w_del * np.sum(del_pen))

    # Step 5: Return lexicographic scores + details
    details = {
        "hard_score": hard_score,
        "soft_score": soft_score,
        "symmetry_penalty": sym_pen,
        "balance_penalty": bal_pen,
        "ten_percent_penalty": ten_pen,
        "disorientation_violations": dis_viol,
        "contiguity_overage": con_over,
        "target_count_penalty": tgt_pen,
        "grouping_penalty": grp_pen,
        "staggering_penalty": stg_pen,
        "damtol_penalty": dam_pen,
        "covering_penalty": cov_pen,
        "delta_n_penalty": del_pen,
        "panel_counts": counts,
    }

    return hard_score, soft_score, details


def evaluate_vectorized_legacy(
    mask: np.ndarray,
    master_angles: np.ndarray,
    **kwargs
) -> Tuple[float, Dict[str, np.ndarray]]:
    """
    Backward-compatible wrapper for old fitness API.

    Combines hard + soft using Big-M method.

    Returns:
        fitness: float, 1.0 / (1.0 + hard * 1e9 + soft)
        details: dict of penalty arrays
    """
    hard, soft, details = evaluate_vectorized(mask, master_angles, **kwargs)
    combined_penalty = hard * 1e9 + soft
    fitness = 1.0 / (1.0 + combined_penalty)
    details["fitness"] = fitness
    return fitness, details
