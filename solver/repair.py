import numpy as np
from numba import njit, int8
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45

@njit(cache=True)
def repair_contiguity_lamarckian(full_stack, max_limit):
    """
    Fixes contiguity violations in-place.
    Strategy: If a block is too long, flip the excess ply to a valid neighbor type.
    Crucial: Maintains Symmetry by editing half-stack.
    """
    n_total = len(full_stack)
    half_n = n_total // 2

    # We only repair the first half, then mirror.
    # This guarantees we don't break symmetry.

    current_run = 1
    last_val = full_stack[0]

    # Iterate through HALF stack
    for i in range(1, half_n):
        val = full_stack[i]
        if val == last_val:
            current_run += 1
            if current_run > max_limit:
                # VIOLATION FOUND!
                # Repair Strategy: Swap with a valid alternative.
                # Heuristic: Try to pick an angle that doesn't cause
                # disorientation with previous ply.

                # Simple deterministic fix:
                # If 0/90 -> change to 45. If 45/-45 -> change to 0 or 90.
                if val == PLY_0 or val == PLY_90:
                    full_stack[i] = PLY_45 # Change to 45
                else:
                    full_stack[i] = PLY_0 # Change to 0

                # Reset run
                current_run = 1
                last_val = full_stack[i]
        else:
            current_run = 1
            last_val = val

    # RE-MIRROR to ensure symmetry is kept
    # Copy first half to second half reversed
    for i in range(half_n):
        full_stack[n_total - 1 - i] = full_stack[i]

    return full_stack

@njit(cache=True)
def repair_damtol_lamarckian(full_stack):
    """
    Ensures outer ply (Index 0) is not 0 degrees.
    """
    if full_stack[0] == PLY_0:
        # Find nearest non-0 ply in the half-stack
        n = len(full_stack) // 2
        swap_idx = -1

        for i in range(1, n):
            if full_stack[i] != PLY_0:
                swap_idx = i
                break

        if swap_idx != -1:
            # SWAP
            temp = full_stack[0]
            full_stack[0] = full_stack[swap_idx]
            full_stack[swap_idx] = temp

            # Mirror the change
            full_stack[-1] = full_stack[0]
            full_stack[len(full_stack) - 1 - swap_idx] = full_stack[swap_idx]

    return full_stack
