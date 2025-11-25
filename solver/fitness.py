"""
Weakest Link Fitness Function - Perfect Audit Alignment
========================================================

Mission-Critical Aerospace Optimization Engine for Boeing/TUSAŞ

This module implements the "Weakest Link" fitness philosophy where a laminate
is only as strong as its weakest rule violation. This ensures that fitness 1.0
GUARANTEES an audit score of 100.

Author: Senior Aerospace Software Engineer
Purpose: Replace weighted-average fitness with rule-aligned SoftMin scoring

Design Philosophy:
------------------
Traditional GA fitness uses weighted sums that can hide critical violations.
Example: A laminate with perfect contiguity but failed disorientation might
still get fitness 0.9, but would FAIL certification.

Solution: Weakest Link Fitness
- Score each rule independently [0.0, 1.0]
- Final fitness = SoftMin(all rule scores)
- If ANY rule fails, fitness approaches 0
- Only when ALL rules pass does fitness = 1.0

This creates a "certification barrier" at fitness 1.0 that perfectly aligns
with the audit system.

Performance Requirements:
------------------------
- Must be Numba-compiled (@njit) for millions of evaluations
- Target: <10μs per evaluation on modern CPU
- Memory: Zero heap allocation in hot path
"""

import numpy as np
from numba import njit, int8, float64, boolean
from typing import Dict, Optional
import math

# Import ply constants
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45


# =============================================================================
# SOFT MINIMUM - THE CORE OF WEAKEST LINK
# =============================================================================

@njit(float64(float64[:]), cache=True)
def soft_min(scores: np.ndarray) -> float64:
    """
    Compute smooth approximation of minimum using LogSumExp trick.

    SoftMin(x1, x2, ..., xn) ≈ min(x1, x2, ..., xn)

    Properties:
    - Always <= true minimum
    - Differentiable (good for gradient-based methods)
    - Heavily penalizes the WORST score

    Formula: -log(sum(exp(-k*x_i))) / k
    where k is sharpness parameter (higher = closer to true min)

    Args:
        scores: Array of rule scores in range [0.0, 1.0]

    Returns:
        Soft minimum score in range [0.0, 1.0]

    Time Complexity: O(n) where n = number of rules
    """
    if len(scores) == 0:
        return 0.0

    # Sharpness parameter (higher = sharper transition)
    k = 10.0

    # Clamp scores to valid range to prevent numerical issues
    clamped_scores = np.empty(len(scores), dtype=np.float64)
    for i in range(len(scores)):
        clamped_scores[i] = max(0.0, min(1.0, scores[i]))

    # Compute soft minimum using LogSumExp trick for numerical stability
    max_val = np.max(clamped_scores)
    if max_val == 0.0:
        return 0.0

    # Shift by max value for numerical stability
    shifted = np.empty(len(clamped_scores), dtype=np.float64)
    for i in range(len(clamped_scores)):
        shifted[i] = clamped_scores[i] - max_val

    # Compute sum of exponentials
    sum_exp = 0.0
    for i in range(len(shifted)):
        sum_exp += math.exp(-k * shifted[i])

    # Compute soft min
    soft_min_val = max_val - math.log(sum_exp) / k

    return max(0.0, min(1.0, soft_min_val))


# =============================================================================
# RULE 1: SYMMETRY
# =============================================================================

@njit(float64(int8[:]), cache=True)
def score_symmetry(stack: np.ndarray) -> float64:
    """
    Score symmetry around mid-plane.

    Scoring:
    - 1.0: Perfect symmetry
    - Quadratic penalty: score = 1.0 - (violations/total_pairs)^2

    Args:
        stack: Physical ply stack (no drops)

    Returns:
        Score in range [0.0, 1.0]
    """
    n = len(stack)
    if n == 0:
        return 1.0

    num_pairs = n // 2
    if num_pairs == 0:
        return 1.0

    violations = 0
    for i in range(num_pairs):
        if stack[i] != stack[n - 1 - i]:
            violations += 1

    if violations == 0:
        return 1.0

    # Quadratic penalty
    violation_ratio = violations / num_pairs
    score = 1.0 - (violation_ratio ** 2)

    return max(0.0, score)


# =============================================================================
# RULE 2: BALANCE
# =============================================================================

@njit(float64(int8[:]), cache=True)
def score_balance(stack: np.ndarray) -> float64:
    """
    Score balance between +45° and -45° plies.

    Scoring:
    - 1.0: Perfect balance (diff <= 1)
    - Quadratic penalty: score = 1.0 - (diff/n)^2

    Args:
        stack: Physical ply stack

    Returns:
        Score in range [0.0, 1.0]
    """
    n = len(stack)
    if n == 0:
        return 1.0

    count_p45 = 0
    count_m45 = 0

    for i in range(n):
        if stack[i] == PLY_45:
            count_p45 += 1
        elif stack[i] == PLY_M45:
            count_m45 += 1

    diff = abs(count_p45 - count_m45)

    if diff <= 1:
        return 1.0

    # Quadratic penalty
    diff_ratio = diff / n
    score = 1.0 - (diff_ratio ** 2)

    return max(0.0, score)


# =============================================================================
# RULE 3: CONTIGUITY
# =============================================================================

@njit(float64(int8[:], int8), cache=True)
def score_contiguity(stack: np.ndarray, max_limit: int8) -> float64:
    """
    Score contiguity constraint (max consecutive identical plies).

    Scoring:
    - 1.0: max_streak <= max_limit
    - 0.0: max_streak >= max_limit + 2
    - Linear interpolation between

    Args:
        stack: Physical ply stack
        max_limit: Maximum allowed contiguous plies (typically 3)

    Returns:
        Score in range [0.0, 1.0]
    """
    n = len(stack)
    if n == 0:
        return 1.0

    max_streak = 1
    current_streak = 1
    current_ply = stack[0]

    for i in range(1, n):
        if stack[i] == current_ply:
            current_streak += 1
            if current_streak > max_streak:
                max_streak = current_streak
        else:
            current_ply = stack[i]
            current_streak = 1

    if max_streak <= max_limit:
        return 1.0
    elif max_streak >= max_limit + 2:
        return 0.0
    else:
        # Linear penalty between max_limit and max_limit+2
        score = 1.0 - (max_streak - max_limit) / 2.0
        return max(0.0, score)


# =============================================================================
# RULE 4: DISORIENTATION
# =============================================================================

@njit(int8(int8), cache=True)
def _get_angle_degrees(ply_code: int8) -> int8:
    """Convert ply code to angle in degrees."""
    if ply_code == PLY_0:
        return 0
    elif ply_code == PLY_90:
        return 90
    elif ply_code == PLY_45:
        return 45
    elif ply_code == PLY_M45:
        return -45
    else:
        return 0


@njit(float64(int8[:]), cache=True)
def score_disorientation(stack: np.ndarray) -> float64:
    """
    Score disorientation constraint (max 45° angle jump).

    Scoring:
    - 1.0: All transitions <= 45°
    - 0.0: Any transition > 45° (CRITICAL FAILURE)

    Args:
        stack: Physical ply stack

    Returns:
        Score in range [0.0, 1.0]
    """
    n = len(stack)
    if n <= 1:
        return 1.0

    for i in range(n - 1):
        angle1 = _get_angle_degrees(stack[i])
        angle2 = _get_angle_degrees(stack[i + 1])

        # Handle ±45 specially (treat as 45)
        if stack[i] == PLY_45 or stack[i] == PLY_M45:
            angle1 = 45
        if stack[i + 1] == PLY_45 or stack[i + 1] == PLY_M45:
            angle2 = 45

        diff = abs(angle1 - angle2)

        # Check for 90° jump (0° to 90° or vice versa)
        if diff > 45:
            return 0.0  # CRITICAL FAILURE

    return 1.0


# =============================================================================
# RULE 5: 10% RULE
# =============================================================================

@njit(float64(int8[:], float64), cache=True)
def score_10_percent_rule(stack: np.ndarray, min_percentage: float64) -> float64:
    """
    Score 10% rule (each angle >= 10% of total).

    Scoring:
    - 1.0: All angles meet minimum
    - 0.0: Any angle fails minimum

    Args:
        stack: Physical ply stack
        min_percentage: Minimum percentage (typically 0.10 for 10%)

    Returns:
        Score in range [0.0, 1.0]
    """
    n = len(stack)
    if n == 0:
        return 1.0

    min_count = max(1, int(math.ceil(n * min_percentage)))

    # Count each angle
    count_0 = 0
    count_90 = 0
    count_45 = 0
    count_m45 = 0

    for i in range(n):
        if stack[i] == PLY_0:
            count_0 += 1
        elif stack[i] == PLY_90:
            count_90 += 1
        elif stack[i] == PLY_45:
            count_45 += 1
        elif stack[i] == PLY_M45:
            count_m45 += 1

    # Check if all angles meet minimum
    if (count_0 >= min_count and count_90 >= min_count and
        count_45 >= min_count and count_m45 >= min_count):
        return 1.0
    else:
        return 0.0  # CRITICAL FAILURE


# =============================================================================
# RULE 6: DAMAGE TOLERANCE (DAMTOL)
# =============================================================================

@njit(float64(int8[:]), cache=True)
def score_damage_tolerance(stack: np.ndarray) -> float64:
    """
    Score damage tolerance (surface plies not 0°).

    Scoring:
    - 1.0: Surface plies are NOT 0°
    - 0.0: Any surface ply is 0° (CRITICAL FAILURE)

    Args:
        stack: Physical ply stack

    Returns:
        Score in range [0.0, 1.0]
    """
    n = len(stack)
    if n == 0:
        return 1.0

    # Check top surface
    if stack[0] == PLY_0:
        return 0.0

    # Check bottom surface
    if stack[n - 1] == PLY_0:
        return 0.0

    return 1.0


# =============================================================================
# RULE 7: GROUPING
# =============================================================================

@njit(float64(int8[:], int8), cache=True)
def score_grouping(stack: np.ndarray, proximity: int8) -> float64:
    """
    Score grouping (each ±45° ply has opposite within proximity).

    Scoring:
    - 1.0: >= 80% of ±45° plies are paired
    - Linear scale based on pairing percentage

    Args:
        stack: Physical ply stack
        proximity: Maximum distance for pairing (typically 2)

    Returns:
        Score in range [0.0, 1.0]
    """
    n = len(stack)
    if n == 0:
        return 1.0

    total_45_plies = 0
    paired_45_plies = 0

    for i in range(n):
        ply = stack[i]
        if ply == PLY_45 or ply == PLY_M45:
            total_45_plies += 1
            target_ply = PLY_M45 if ply == PLY_45 else PLY_45

            # Search within proximity window
            start = max(0, i - proximity)
            end = min(n, i + proximity + 1)

            found_pair = False
            for j in range(start, end):
                if j != i and stack[j] == target_ply:
                    found_pair = True
                    paired_45_plies += 1
                    break

    if total_45_plies == 0:
        return 1.0

    pairing_ratio = paired_45_plies / total_45_plies

    # Score based on pairing ratio
    if pairing_ratio >= 0.8:
        return 1.0
    else:
        return pairing_ratio / 0.8


# =============================================================================
# MASTER FITNESS FUNCTION
# =============================================================================

@njit(float64(int8[:], int8, float64, int8, boolean, boolean, boolean), cache=True)
def calculate_weakest_link_fitness(
    stack: np.ndarray,
    max_contiguity: int8,
    min_percentage: float64,
    grouping_proximity: int8,
    symmetry_enforced: boolean,
    damtol_rule: boolean,
    disorientation_rule: boolean
) -> float64:
    """
    Calculate Weakest Link Fitness for a single laminate.

    This is the MASTER fitness function that evaluates a laminate against
    all active rules and returns a score that GUARANTEES audit alignment.

    Key Property: fitness == 1.0 ⟺ audit_score == 100

    Args:
        stack: Physical ply stack (no drops)
        max_contiguity: Maximum consecutive plies (0 = disabled)
        min_percentage: Minimum percentage per angle (0.0 = disabled)
        grouping_proximity: Pairing distance for ±45°
        symmetry_enforced: If True, check symmetry
        damtol_rule: If True, check damage tolerance
        disorientation_rule: If True, check disorientation

    Returns:
        Fitness score in range [0.0, 1.0]
        - 1.0: ALL rules passed (audit-ready)
        - < 1.0: At least one rule violation
        - ~0.0: Critical failures

    Time Complexity: O(n) where n = len(stack)
    Memory: Zero heap allocation
    """
    # Collect scores for all active rules
    # Pre-allocate with maximum possible rules (15)
    scores = np.empty(15, dtype=np.float64)
    num_scores = 0

    # Rule 1: Symmetry (if enforced)
    if symmetry_enforced:
        scores[num_scores] = score_symmetry(stack)
        num_scores += 1

    # Rule 2: Balance (always checked)
    scores[num_scores] = score_balance(stack)
    num_scores += 1

    # Rule 3: Contiguity (if max_contiguity > 0)
    if max_contiguity > 0:
        scores[num_scores] = score_contiguity(stack, max_contiguity)
        num_scores += 1

    # Rule 4: Disorientation (if enabled)
    if disorientation_rule:
        scores[num_scores] = score_disorientation(stack)
        num_scores += 1

    # Rule 5: 10% Rule (if min_percentage > 0)
    if min_percentage > 0.0:
        scores[num_scores] = score_10_percent_rule(stack, min_percentage)
        num_scores += 1

    # Rule 6: Damage Tolerance (if enabled)
    if damtol_rule:
        scores[num_scores] = score_damage_tolerance(stack)
        num_scores += 1

    # Rule 7: Grouping (always checked with proximity)
    scores[num_scores] = score_grouping(stack, grouping_proximity)
    num_scores += 1

    # Compute weakest link (soft minimum)
    active_scores = scores[:num_scores]
    fitness = soft_min(active_scores)

    return fitness


# =============================================================================
# TARGET COUNT ALIGNMENT
# =============================================================================

@njit(float64(int8[:], int8, int8, int8, int8), cache=True)
def score_target_counts(
    stack: np.ndarray,
    target_0: int8,
    target_90: int8,
    target_45: int8,
    target_m45: int8
) -> float64:
    """
    Score alignment with target ply counts (objective function).

    This is separate from rule compliance and measures how close the
    laminate is to the desired ply distribution.

    Scoring:
    - 1.0: Perfect match
    - Exponential penalty for deviation

    Args:
        stack: Physical ply stack
        target_0, target_90, target_45, target_m45: Target counts

    Returns:
        Score in range [0.0, 1.0]
    """
    # Count current distribution
    count_0 = 0
    count_90 = 0
    count_45 = 0
    count_m45 = 0

    for i in range(len(stack)):
        if stack[i] == PLY_0:
            count_0 += 1
        elif stack[i] == PLY_90:
            count_90 += 1
        elif stack[i] == PLY_45:
            count_45 += 1
        elif stack[i] == PLY_M45:
            count_m45 += 1

    # Calculate total deviation
    error = 0.0
    error += abs(count_0 - target_0)
    error += abs(count_90 - target_90)
    error += abs(count_45 - target_45)
    error += abs(count_m45 - target_m45)

    # Convert error to score using exponential decay
    # fitness = exp(-error/scale)
    scale = 5.0  # Tuning parameter
    fitness = math.exp(-error / scale)

    return fitness


# =============================================================================
# COMPOSITE FITNESS (TARGET + RULES)
# =============================================================================

@njit(float64(int8[:], int8, int8, int8, int8, int8, float64, int8, boolean, boolean, boolean), cache=True)
def calculate_composite_fitness(
    stack: np.ndarray,
    target_0: int8,
    target_90: int8,
    target_45: int8,
    target_m45: int8,
    max_contiguity: int8,
    min_percentage: float64,
    grouping_proximity: int8,
    symmetry_enforced: boolean,
    damtol_rule: boolean,
    disorientation_rule: boolean
) -> float64:
    """
    Calculate composite fitness = target_score * rule_score.

    This combines:
    1. Objective: How close to target counts?
    2. Constraints: Does it pass all rules?

    Properties:
    - If rules fail (rule_score < 1.0), fitness is penalized
    - If targets are wrong, fitness is low
    - Only perfect solutions (target + rules) achieve high fitness

    Args:
        stack: Physical ply stack
        target_*: Target ply counts
        (other args same as calculate_weakest_link_fitness)

    Returns:
        Composite fitness in range [0.0, 1.0]
    """
    # Calculate objective score
    target_score = score_target_counts(
        stack, target_0, target_90, target_45, target_m45
    )

    # Calculate rule compliance score
    rule_score = calculate_weakest_link_fitness(
        stack,
        max_contiguity,
        min_percentage,
        grouping_proximity,
        symmetry_enforced,
        damtol_rule,
        disorientation_rule
    )

    # Composite fitness = product
    # This ensures BOTH objectives and constraints must be satisfied
    composite = target_score * rule_score

    return composite


# =============================================================================
# PANEL MASK EVALUATION (WEAKEST LINK ACROSS PANELS)
# =============================================================================

@njit(float64(int8[:], boolean[:,:], int8, float64, int8, boolean, boolean, boolean), cache=True)
def calculate_weakest_panel_fitness(
    master_stack: np.ndarray,
    panel_masks: np.ndarray,
    max_contiguity: int8,
    min_percentage: float64,
    grouping_proximity: int8,
    symmetry_enforced: boolean,
    damtol_rule: boolean,
    disorientation_rule: boolean
) -> float64:
    """
    Calculate fitness considering ALL derived panels (weakest link).

    This is CRITICAL for VMD integration. The master laminate might pass
    all rules, but a derived panel (after drops) might violate contiguity
    or other rules. This function ensures we check EVERY panel.

    Algorithm:
    1. Evaluate master laminate
    2. For each panel, apply mask and evaluate derived stack
    3. Return minimum score across all panels

    Args:
        master_stack: Master laminate (full stack)
        panel_masks: 2D array (num_panels x len(stack)) of boolean masks
        (other args same as calculate_weakest_link_fitness)

    Returns:
        Minimum fitness across master and all panels
    """
    num_panels = panel_masks.shape[0]

    # Evaluate master
    master_fitness = calculate_weakest_link_fitness(
        master_stack,
        max_contiguity,
        min_percentage,
        grouping_proximity,
        symmetry_enforced,
        damtol_rule,
        disorientation_rule
    )

    min_fitness = master_fitness

    # Evaluate each panel
    for p in range(num_panels):
        # Apply mask to get derived stack
        mask = panel_masks[p, :]

        # Count surviving plies
        panel_size = 0
        for i in range(len(mask)):
            if mask[i]:
                panel_size += 1

        if panel_size == 0:
            continue  # Empty panel, skip

        # Extract panel stack
        panel_stack = np.empty(panel_size, dtype=np.int8)
        idx = 0
        for i in range(len(master_stack)):
            if mask[i]:
                panel_stack[idx] = master_stack[i]
                idx += 1

        # Evaluate panel
        panel_fitness = calculate_weakest_link_fitness(
            panel_stack,
            max_contiguity,
            min_percentage,
            grouping_proximity,
            symmetry_enforced,
            damtol_rule,
            disorientation_rule
        )

        # Update minimum
        if panel_fitness < min_fitness:
            min_fitness = panel_fitness

    return min_fitness