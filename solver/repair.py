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


@njit(cache=True)
def _get_ply_angle(ply_code):
    """
    Convert ply code to actual angle in degrees.

    PLY_0 = 0 -> 0°
    PLY_90 = 1 -> 90°
    PLY_45 = 2 -> 45°
    PLY_M45 = 3 -> -45°
    """
    if ply_code == 0:  # PLY_0
        return 0
    elif ply_code == 1:  # PLY_90
        return 90
    elif ply_code == 2:  # PLY_45
        return 45
    elif ply_code == 3:  # PLY_M45
        return -45
    else:
        return 0


@njit(cache=True)
def repair_disorientation_lamarckian(full_stack):
    """
    Fixes disorientation violations (angle jumps > 45°).

    Phase 9.6: NEW REPAIR FUNCTION

    Strategy: If consecutive plies have angle difference > 45°,
    swap the second ply with a valid alternative that reduces the jump.

    Maintains symmetry by working on half-stack and mirroring.

    :param full_stack: Full laminate DNA array
    :return: Repaired stack
    """
    n_total = len(full_stack)
    half_n = n_total // 2

    # Repair only in the first half, then mirror
    for i in range(half_n - 1):
        angle1 = _get_ply_angle(full_stack[i])
        angle2 = _get_ply_angle(full_stack[i + 1])

        # Calculate absolute angle difference
        diff = abs(angle1 - angle2)

        # If difference > 45°, we have a violation
        if diff > 45:
            # VIOLATION FOUND!
            # Repair Strategy: Change the second ply to a valid alternative
            # that minimizes angle jump

            # Heuristic: If current angle is 0 or 90, try ±45
            # If current angle is ±45, try 0 or 90
            current_ply = full_stack[i + 1]

            if current_ply == PLY_0 or current_ply == PLY_90:
                # Try 45° as alternative (good intermediate angle)
                full_stack[i + 1] = PLY_45
            else:
                # Try 0° as alternative
                full_stack[i + 1] = PLY_0

    # RE-MIRROR to ensure symmetry is kept
    for i in range(half_n):
        full_stack[n_total - 1 - i] = full_stack[i]

    return full_stack
