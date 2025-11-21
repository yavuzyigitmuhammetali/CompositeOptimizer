import numpy as np
from numba import int8, boolean, njit

# Constants
PLY_0 = int8(0)
PLY_90 = int8(1)
PLY_45 = int8(2)
PLY_M45 = int8(3)

class LaminateDNA:
    @staticmethod
    def create_random(n_plies: int) -> np.ndarray:
        return np.random.randint(0, 4, size=n_plies, dtype=np.int8)

    @staticmethod
    def create_from_list(angle_list: list) -> np.ndarray:
        mapping = {0: PLY_0, 90: PLY_90, 45: PLY_45, -45: PLY_M45}
        try:
            encoded = [mapping[a] for a in angle_list]
        except KeyError as e:
            raise ValueError(f"Invalid angle: {e}. Allowed: 0, 90, 45, -45")
        return np.array(encoded, dtype=np.int8)

    @staticmethod
    def decode_to_list(dna_array: np.ndarray) -> list:
        mapping_rev = {PLY_0: 0, PLY_90: 90, PLY_45: 45, PLY_M45: -45}
        return [mapping_rev[val] for val in dna_array]

# --- JIT COMPILED KERNELS ---

@njit(int8[:](int8[:]), cache=True)
def get_symmetry_mirror(half_stack):
    n = len(half_stack)
    full_stack = np.empty(n * 2, dtype=np.int8)
    full_stack[:n] = half_stack
    full_stack[n:] = half_stack[::-1]
    return full_stack

@njit(boolean(int8[:]), cache=True)
def check_balance_fast(stack):
    diff = 0
    n = len(stack)
    for i in range(n):
        val = stack[i]
        if val == 2:  # +45
            diff += 1
        elif val == 3: # -45
            diff -= 1
    return diff == 0

@njit(boolean(int8[:], int8), cache=True)
def check_contiguity_fast(stack, max_limit):
    n = len(stack)
    if n == 0: return True
    current_run = 1
    last_val = stack[0]
    for i in range(1, n):
        val = stack[i]
        if val == last_val:
            current_run += 1
            if current_run > max_limit:
                return False
        else:
            current_run = 1
            last_val = val
    return True

@njit(int8(int8[:]), cache=True)
def count_disorientation_violations(stack):
    violations = 0
    n = len(stack)
    for i in range(n - 1):
        u = stack[i]
        v = stack[i+1]
        # Check 0(0)-90(1) interaction
        if (u == 0 and v == 1) or (u == 1 and v == 0):
            violations += 1
    return violations
