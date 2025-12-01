"""
Repair operators to fix constraint violations.

When genetic operators (mutation, crossover) create invalid sequences,
these operators repair them while maintaining as much genetic information
as possible.
"""
import numpy as np
from typing import List, Tuple
from .sequence_generator import (
    VALID_TRANSITIONS, TRANSITION_MATRIX, ANGLE_VALUES,
    is_valid_change
)


def repair_sequence(
    sequence: np.ndarray,
    max_contiguous: int = 4
) -> np.ndarray:
    """
    Full repair of a sequence to satisfy all constraints.
    
    Order of repairs:
    1. Fix disorientation (most critical)
    2. Fix contiguity
    3. Fix balance (while maintaining above)
    4. Ensure symmetry
    
    Args:
        sequence: Potentially invalid sequence
        max_contiguous: Contiguity limit
        
    Returns:
        Repaired sequence
    """
    result = sequence.copy()
    
    # 1. Fix disorientation first
    result = repair_disorientation(result)
    
    # 2. Fix contiguity
    result = repair_contiguity(result, max_contiguous)
    
    # 3. Enforce symmetry
    result = enforce_symmetry(result)
    
    # 4. Fix balance
    result = repair_balance(result)
    
    return result


def repair_disorientation(sequence: np.ndarray) -> np.ndarray:
    """
    Fix disorientation violations by inserting valid transitions.
    """
    result = list(sequence)
    n = len(result)
    
    i = 0
    while i < n - 1:
        current = result[i]
        next_a = result[i + 1]
        
        if not TRANSITION_MATRIX[current, next_a]:
            # Invalid transition - need to fix
            # Strategy: change next_a to something valid
            valid = list(VALID_TRANSITIONS[current])
            
            # If possible, also check what comes after next_a
            if i + 2 < n:
                after = result[i + 2]
                # Find angle that's valid from current AND to after
                valid = [a for a in valid if TRANSITION_MATRIX[a, after]]
            
            if valid:
                result[i + 1] = np.random.choice(valid)
            else:
                # Fallback: use any valid from current
                result[i + 1] = np.random.choice(list(VALID_TRANSITIONS[current]))
        
        i += 1
    
    return np.array(result, dtype=np.int8)


def repair_contiguity(sequence: np.ndarray, max_contiguous: int = 4) -> np.ndarray:
    """
    Fix contiguity violations by breaking long runs.
    """
    result = list(sequence)
    n = len(result)
    
    i = 0
    while i < n:
        # Find run starting at i
        run_start = i
        run_angle = result[i]
        
        while i < n and result[i] == run_angle:
            i += 1
        
        run_length = i - run_start
        
        if run_length > max_contiguous:
            # Need to break this run
            # Insert different angle(s) in the middle
            mid = run_start + max_contiguous - 1
            
            # Find valid replacement
            if mid > 0:
                prev = result[mid - 1]
                valid = [a for a in VALID_TRANSITIONS[prev] if a != run_angle]
                
                # Also check if valid to continue
                if mid + 1 < n:
                    next_a = result[mid + 1]
                    valid = [a for a in valid if next_a in VALID_TRANSITIONS.get(a, set())]
                
                if valid:
                    result[mid] = np.random.choice(valid)
                else:
                    # Just pick something different
                    options = [a for a in range(4) if a != run_angle]
                    result[mid] = np.random.choice(options)
            
            # Reset to recheck from insertion point
            i = mid + 1
    
    return np.array(result, dtype=np.int8)


def enforce_symmetry(sequence: np.ndarray) -> np.ndarray:
    """
    Enforce symmetry by mirroring first half to second half.
    """
    result = sequence.copy()
    n = len(result)
    half = n // 2
    
    for i in range(half):
        result[n - 1 - i] = result[i]
    
    return result


def repair_balance(sequence: np.ndarray) -> np.ndarray:
    """
    Fix balance while maintaining symmetry.
    """
    result = list(sequence)
    n = len(result)
    half = n // 2
    
    count_45 = sum(1 for a in result if a == 1)
    count_m45 = sum(1 for a in result if a == 2)
    
    if count_45 == count_m45:
        return np.array(result, dtype=np.int8)
    
    # Find positions to swap (in first half, will mirror to second)
    if count_45 > count_m45:
        from_angle, to_angle = 1, 2
    else:
        from_angle, to_angle = 2, 1
    
    excess = abs(count_45 - count_m45) // 2
    
    for i in range(half):
        if excess <= 0:
            break
        
        if result[i] == from_angle:
            mirror = n - 1 - i
            
            # Check disorientation constraints
            if is_valid_change(result, i, to_angle):
                result[i] = to_angle
                result[mirror] = to_angle
                excess -= 1
    
    return np.array(result, dtype=np.int8)


def repair_population(
    population: np.ndarray,
    max_contiguous: int = 4
) -> np.ndarray:
    """
    Repair entire population in-place.
    """
    for i in range(len(population)):
        population[i] = repair_sequence(population[i], max_contiguous)
    
    return population
