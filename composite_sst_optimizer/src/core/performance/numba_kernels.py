"""
Numba JIT-compiled kernels for constraint checking.

These functions achieve 10-100x speedup over pure Python.
All functions are compiled to machine code with LLVM.
"""
from numba import njit, prange, types
from numba.typed import Dict as NumbaDict
import numpy as np

# Angle encoding: 0=0°, 1=45°, 2=-45°, 3=90°
ANGLE_VALUES = np.array([0, 45, -45, 90], dtype=np.int8)
ANGLE_TO_INDEX = {0: 0, 45: 1, -45: 2, 90: 3}

# Pre-computed angle differences for disorientation check
# diff[i][j] = minimum angle difference between angle i and angle j
ANGLE_DIFF_MATRIX = np.array([
    [0, 45, 45, 90],   # 0° to others
    [45, 0, 90, 45],   # 45° to others
    [45, 90, 0, 45],   # -45° to others
    [90, 45, 45, 0]    # 90° to others
], dtype=np.int8)


@njit(cache=True)
def check_symmetry_single(laminate: np.ndarray) -> bool:
    """
    Check if a single laminate is symmetric.
    
    Uses early-exit for fast rejection of invalid laminates.
    
    Args:
        laminate: 1D array of ply angles (encoded as indices 0-3)
        
    Returns:
        True if symmetric
    """
    n = len(laminate)
    half = n // 2
    
    for i in range(half):
        if laminate[i] != laminate[n - 1 - i]:
            return False  # Early exit on first mismatch
    
    return True


@njit(parallel=True, cache=True)
def check_symmetry_population(population: np.ndarray) -> np.ndarray:
    """
    Check symmetry for entire population in parallel.
    
    Args:
        population: 2D array (pop_size, n_plies) of encoded angles
        
    Returns:
        Boolean array (pop_size,) - True if symmetric
    """
    n_pop = population.shape[0]
    n_plies = population.shape[1]
    half = n_plies // 2
    
    results = np.empty(n_pop, dtype=np.bool_)
    
    for i in prange(n_pop):
        is_symmetric = True
        for j in range(half):
            if population[i, j] != population[i, n_plies - 1 - j]:
                is_symmetric = False
                break
        results[i] = is_symmetric
    
    return results


@njit(cache=True)
def check_balance_single(laminate: np.ndarray) -> bool:
    """
    Check if +45° count equals -45° count.
    
    Args:
        laminate: 1D array of encoded angles (1=+45°, 2=-45°)
        
    Returns:
        True if balanced
    """
    count_plus45 = 0
    count_minus45 = 0
    
    for angle in laminate:
        if angle == 1:  # +45°
            count_plus45 += 1
        elif angle == 2:  # -45°
            count_minus45 += 1
    
    return count_plus45 == count_minus45


@njit(parallel=True, cache=True)
def check_balance_population(population: np.ndarray) -> np.ndarray:
    """
    Check balance for entire population in parallel.
    
    Args:
        population: 2D array (pop_size, n_plies)
        
    Returns:
        Boolean array (pop_size,)
    """
    n_pop = population.shape[0]
    results = np.empty(n_pop, dtype=np.bool_)
    
    for i in prange(n_pop):
        count_plus = 0
        count_minus = 0
        for j in range(population.shape[1]):
            if population[i, j] == 1:
                count_plus += 1
            elif population[i, j] == 2:
                count_minus += 1
        results[i] = (count_plus == count_minus)
    
    return results


@njit(cache=True)
def get_balance_penalty(laminate: np.ndarray) -> np.int32:
    """
    Get imbalance magnitude (for penalty calculation).
    
    Returns:
        Absolute difference between +45° and -45° counts
    """
    count_plus = 0
    count_minus = 0
    
    for angle in laminate:
        if angle == 1:
            count_plus += 1
        elif angle == 2:
            count_minus += 1
    
    return np.abs(count_plus - count_minus)


@njit(cache=True)
def check_contiguity_single(laminate: np.ndarray, max_consecutive: int = 4) -> bool:
    """
    Check contiguity constraint with early exit.
    
    Args:
        laminate: 1D array of encoded angles
        max_consecutive: Maximum allowed consecutive same-angle plies
        
    Returns:
        True if constraint satisfied
    """
    if len(laminate) < 2:
        return True
    
    current_run = 1
    
    for i in range(1, len(laminate)):
        if laminate[i] == laminate[i - 1]:
            current_run += 1
            if current_run > max_consecutive:
                return False  # Early exit - CRITICAL for performance
        else:
            current_run = 1
    
    return True


@njit(parallel=True, cache=True)
def check_contiguity_population(
    population: np.ndarray, 
    max_consecutive: int = 4
) -> np.ndarray:
    """
    Check contiguity for entire population in parallel.
    
    Args:
        population: 2D array (pop_size, n_plies)
        max_consecutive: Maximum consecutive same-angle plies
        
    Returns:
        Boolean array (pop_size,)
    """
    n_pop = population.shape[0]
    n_plies = population.shape[1]
    results = np.empty(n_pop, dtype=np.bool_)
    
    for i in prange(n_pop):
        valid = True
        current_run = 1
        
        for j in range(1, n_plies):
            if population[i, j] == population[i, j - 1]:
                current_run += 1
                if current_run > max_consecutive:
                    valid = False
                    break
            else:
                current_run = 1
        
        results[i] = valid
    
    return results


@njit(cache=True)
def get_contiguity_penalty(laminate: np.ndarray, max_consecutive: int = 4) -> np.int32:
    """
    Calculate total excess consecutive plies (penalty value).
    
    Returns:
        Sum of (run_length - max_consecutive) for all violating runs
    """
    if len(laminate) < 2:
        return 0
    
    penalty = 0
    current_run = 1
    
    for i in range(1, len(laminate)):
        if laminate[i] == laminate[i - 1]:
            current_run += 1
        else:
            if current_run > max_consecutive:
                penalty += current_run - max_consecutive
            current_run = 1
    
    # Check final run
    if current_run > max_consecutive:
        penalty += current_run - max_consecutive
    
    return penalty


@njit(cache=True)
def check_disorientation_single(
    laminate: np.ndarray, 
    max_angle_diff: int = 45
) -> bool:
    """
    Check disorientation constraint with lookup table.
    
    Args:
        laminate: 1D array of encoded angles (0-3)
        max_angle_diff: Maximum angle difference (typically 45°)
        
    Returns:
        True if constraint satisfied
    """
    if len(laminate) < 2:
        return True
    
    for i in range(len(laminate) - 1):
        angle_diff = ANGLE_DIFF_MATRIX[laminate[i], laminate[i + 1]]
        if angle_diff > max_angle_diff:
            return False
    
    return True


@njit(parallel=True, cache=True)
def check_disorientation_population(
    population: np.ndarray,
    max_angle_diff: int = 45
) -> np.ndarray:
    """
    Check disorientation for entire population in parallel.
    
    Uses pre-computed lookup table for O(1) angle difference.
    
    Args:
        population: 2D array (pop_size, n_plies)
        max_angle_diff: Maximum angle difference
        
    Returns:
        Boolean array (pop_size,)
    """
    n_pop = population.shape[0]
    n_plies = population.shape[1]
    results = np.empty(n_pop, dtype=np.bool_)
    
    for i in prange(n_pop):
        valid = True
        for j in range(n_plies - 1):
            diff = ANGLE_DIFF_MATRIX[population[i, j], population[i, j + 1]]
            if diff > max_angle_diff:
                valid = False
                break
        results[i] = valid
    
    return results


@njit(cache=True)
def get_disorientation_penalty(
    laminate: np.ndarray,
    max_angle_diff: int = 45
) -> np.int32:
    """
    Calculate total disorientation violation penalty.
    
    Returns:
        Sum of excess angle differences
    """
    if len(laminate) < 2:
        return 0
    
    penalty = 0
    
    for i in range(len(laminate) - 1):
        diff = ANGLE_DIFF_MATRIX[laminate[i], laminate[i + 1]]
        if diff > max_angle_diff:
            penalty += diff - max_angle_diff
    
    return penalty


@njit(cache=True)
def check_ten_percent_rule(laminate: np.ndarray, min_fraction: float = 0.1) -> bool:
    """
    Check 10% rule - minimum percentage of each angle.
    
    Args:
        laminate: 1D array of encoded angles
        min_fraction: Minimum fraction (0.1 = 10%)
        
    Returns:
        True if all angles have at least min_fraction
    """
    n = len(laminate)
    min_count = max(1, int(n * min_fraction))
    
    counts = np.zeros(4, dtype=np.int32)
    for angle in laminate:
        counts[angle] += 1
    
    for count in counts:
        if count < min_count:
            return False
    
    return True


@njit(parallel=True, cache=True)
def check_ten_percent_population(
    population: np.ndarray,
    min_fraction: float = 0.1
) -> np.ndarray:
    """
    Check 10% rule for entire population.
    
    Args:
        population: 2D array (pop_size, n_plies)
        min_fraction: Minimum fraction per angle
        
    Returns:
        Boolean array (pop_size,)
    """
    n_pop = population.shape[0]
    n_plies = population.shape[1]
    min_count = max(1, int(n_plies * min_fraction))
    
    results = np.empty(n_pop, dtype=np.bool_)
    
    for i in prange(n_pop):
        counts = np.zeros(4, dtype=np.int32)
        for j in range(n_plies):
            counts[population[i, j]] += 1
        
        valid = True
        for c in counts:
            if c < min_count:
                valid = False
                break
        results[i] = valid
    
    return results


@njit(cache=True)
def check_covering_rule(laminate: np.ndarray) -> bool:
    """
    Check covering rule - surface plies should be ±45°.
    
    Args:
        laminate: 1D array of encoded angles
        
    Returns:
        True if outer plies are ±45° (encoded as 1 or 2)
    """
    if len(laminate) < 2:
        return True
    
    # Check first and last ply
    first_ok = (laminate[0] == 1 or laminate[0] == 2)  # ±45°
    last_ok = (laminate[-1] == 1 or laminate[-1] == 2)
    
    return first_ok and last_ok


@njit(parallel=True, cache=True)
def compute_all_constraints_population(
    population: np.ndarray,
    max_contiguous: int = 4,
    max_disorientation: int = 45,
    min_percent: float = 0.1,
    check_covering: bool = True
) -> tuple:
    """
    Compute ALL constraints for entire population in one pass.
    
    This is the MOST PERFORMANCE-CRITICAL function.
    Processes all constraints together to maximize cache efficiency.
    
    Args:
        population: 2D array (pop_size, n_plies) of encoded angles
        max_contiguous: Contiguity limit
        max_disorientation: Max angle change
        min_percent: 10% rule threshold
        check_covering: Whether to check covering rule
        
    Returns:
        Tuple of:
        - is_feasible: Boolean array (pop_size,) - all constraints pass
        - symmetry_ok: Boolean array
        - balance_ok: Boolean array
        - contiguity_ok: Boolean array
        - disorientation_ok: Boolean array
        - ten_percent_ok: Boolean array
        - covering_ok: Boolean array
    """
    n_pop = population.shape[0]
    n_plies = population.shape[1]
    half = n_plies // 2
    min_count = max(1, int(n_plies * min_percent))
    
    # Pre-allocate all result arrays
    symmetry_ok = np.empty(n_pop, dtype=np.bool_)
    balance_ok = np.empty(n_pop, dtype=np.bool_)
    contiguity_ok = np.empty(n_pop, dtype=np.bool_)
    disorientation_ok = np.empty(n_pop, dtype=np.bool_)
    ten_percent_ok = np.empty(n_pop, dtype=np.bool_)
    covering_ok = np.empty(n_pop, dtype=np.bool_)
    is_feasible = np.empty(n_pop, dtype=np.bool_)
    
    for i in prange(n_pop):
        # === SYMMETRY ===
        sym_ok = True
        for j in range(half):
            if population[i, j] != population[i, n_plies - 1 - j]:
                sym_ok = False
                break
        symmetry_ok[i] = sym_ok
        
        # === BALANCE ===
        count_plus = 0
        count_minus = 0
        counts = np.zeros(4, dtype=np.int32)
        
        for j in range(n_plies):
            angle = population[i, j]
            counts[angle] += 1
            if angle == 1:
                count_plus += 1
            elif angle == 2:
                count_minus += 1
        
        balance_ok[i] = (count_plus == count_minus)
        
        # === 10% RULE (using counts from balance) ===
        ten_ok = True
        for c in counts:
            if c < min_count:
                ten_ok = False
                break
        ten_percent_ok[i] = ten_ok
        
        # === CONTIGUITY ===
        cont_ok = True
        current_run = 1
        for j in range(1, n_plies):
            if population[i, j] == population[i, j - 1]:
                current_run += 1
                if current_run > max_contiguous:
                    cont_ok = False
                    break
            else:
                current_run = 1
        contiguity_ok[i] = cont_ok
        
        # === DISORIENTATION ===
        dis_ok = True
        for j in range(n_plies - 1):
            diff = ANGLE_DIFF_MATRIX[population[i, j], population[i, j + 1]]
            if diff > max_disorientation:
                dis_ok = False
                break
        disorientation_ok[i] = dis_ok
        
        # === COVERING ===
        if check_covering and n_plies >= 2:
            first_ok = (population[i, 0] == 1 or population[i, 0] == 2)
            last_ok = (population[i, n_plies - 1] == 1 or population[i, n_plies - 1] == 2)
            covering_ok[i] = first_ok and last_ok
        else:
            covering_ok[i] = True
        
        # === OVERALL FEASIBILITY ===
        is_feasible[i] = (sym_ok and balance_ok[i] and cont_ok and 
                         dis_ok and ten_ok and covering_ok[i])
    
    return (is_feasible, symmetry_ok, balance_ok, contiguity_ok,
            disorientation_ok, ten_percent_ok, covering_ok)


@njit(parallel=True, cache=True)
def compute_penalties_population(
    population: np.ndarray,
    max_contiguous: int = 4,
    max_disorientation: int = 45,
    min_percent: float = 0.1,
    w_symmetry: float = 1000.0,
    w_balance: float = 100.0,
    w_contiguity: float = 50.0,
    w_disorientation: float = 50.0,
    w_ten_percent: float = 10.0
) -> np.ndarray:
    """
    Compute weighted penalty scores for entire population.
    
    Lower penalty = better solution. Zero = fully feasible.
    
    Args:
        population: 2D array (pop_size, n_plies)
        w_*: Weight for each constraint type
        
    Returns:
        Float array (pop_size,) of penalty scores
    """
    n_pop = population.shape[0]
    n_plies = population.shape[1]
    half = n_plies // 2
    min_count = max(1, int(n_plies * min_percent))
    
    penalties = np.zeros(n_pop, dtype=np.float64)
    
    for i in prange(n_pop):
        penalty = 0.0
        
        # Symmetry penalty
        for j in range(half):
            if population[i, j] != population[i, n_plies - 1 - j]:
                penalty += w_symmetry
        
        # Balance penalty
        count_plus = 0
        count_minus = 0
        counts = np.zeros(4, dtype=np.int32)
        
        for j in range(n_plies):
            angle = population[i, j]
            counts[angle] += 1
            if angle == 1:
                count_plus += 1
            elif angle == 2:
                count_minus += 1
        
        penalty += w_balance * np.abs(count_plus - count_minus)
        
        # 10% rule penalty
        for c in counts:
            if c < min_count:
                penalty += w_ten_percent * (min_count - c)
        
        # Contiguity penalty
        current_run = 1
        for j in range(1, n_plies):
            if population[i, j] == population[i, j - 1]:
                current_run += 1
            else:
                if current_run > max_contiguous:
                    penalty += w_contiguity * (current_run - max_contiguous)
                current_run = 1
        if current_run > max_contiguous:
            penalty += w_contiguity * (current_run - max_contiguous)
        
        # Disorientation penalty
        for j in range(n_plies - 1):
            diff = ANGLE_DIFF_MATRIX[population[i, j], population[i, j + 1]]
            if diff > max_disorientation:
                penalty += w_disorientation * (diff - max_disorientation)
        
        penalties[i] = penalty
    
    return penalties


# === ENCODING/DECODING UTILITIES ===

@njit(cache=True)
def encode_angles(angles: np.ndarray) -> np.ndarray:
    """
    Convert angle values to indices (0°→0, 45°→1, -45°→2, 90°→3).
    
    Args:
        angles: Array of angle values (0, 45, -45, 90)
        
    Returns:
        Array of indices (0, 1, 2, 3)
    """
    encoded = np.empty(len(angles), dtype=np.int8)
    
    for i in range(len(angles)):
        if angles[i] == 0:
            encoded[i] = 0
        elif angles[i] == 45:
            encoded[i] = 1
        elif angles[i] == -45:
            encoded[i] = 2
        elif angles[i] == 90:
            encoded[i] = 3
        else:
            encoded[i] = 0  # Default
    
    return encoded


@njit(cache=True)
def decode_angles(encoded: np.ndarray) -> np.ndarray:
    """
    Convert indices back to angle values.
    
    Args:
        encoded: Array of indices (0, 1, 2, 3)
        
    Returns:
        Array of angle values (0, 45, -45, 90)
    """
    angles = np.empty(len(encoded), dtype=np.int16)
    
    for i in range(len(encoded)):
        if encoded[i] == 0:
            angles[i] = 0
        elif encoded[i] == 1:
            angles[i] = 45
        elif encoded[i] == 2:
            angles[i] = -45
        elif encoded[i] == 3:
            angles[i] = 90
    
    return angles


# === WARM-UP FUNCTION ===

def warm_up_jit():
    """
    Trigger JIT compilation for all functions.
    
    Call this ONCE at startup to avoid compilation latency during optimization.
    """
    # Create dummy data
    dummy_single = np.array([0, 1, 2, 3, 3, 2, 1, 0], dtype=np.int8)
    dummy_pop = np.zeros((10, 8), dtype=np.int8)
    
    # Warm up single functions
    _ = check_symmetry_single(dummy_single)
    _ = check_balance_single(dummy_single)
    _ = check_contiguity_single(dummy_single, 4)
    _ = check_disorientation_single(dummy_single, 45)
    _ = check_ten_percent_rule(dummy_single, 0.1)
    _ = check_covering_rule(dummy_single)
    _ = get_balance_penalty(dummy_single)
    _ = get_contiguity_penalty(dummy_single, 4)
    _ = get_disorientation_penalty(dummy_single, 45)
    _ = encode_angles(np.array([0, 45, -45, 90]))
    _ = decode_angles(dummy_single)
    
    # Warm up population functions
    _ = check_symmetry_population(dummy_pop)
    _ = check_balance_population(dummy_pop)
    _ = check_contiguity_population(dummy_pop, 4)
    _ = check_disorientation_population(dummy_pop, 45)
    _ = check_ten_percent_population(dummy_pop, 0.1)
    _ = compute_all_constraints_population(dummy_pop)
    _ = compute_penalties_population(dummy_pop)
    
    print("JIT warm-up complete!")
