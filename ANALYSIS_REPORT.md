# DEEP DIAGNOSTIC REPORT: Symmetry Fighting & Drop Clustering

**Date:** November 27, 2025
**Author:** Diagnostic Agent
**Subject:** Root Cause Analysis of Convergence Issues

## 1. Executive Summary
The diagnostic investigation has **confirmed** both suspected issues:
1.  **Symmetry Fighting:** The `_smart_mutate` operator in `solver/ga_engine.py` ignores the `symmetry_enforced` flag, actively breaking symmetry during the "Smart Mutation" phase. This forces the GA into a "repair loop," wasting generations fixing what it just broke.
2.  **Drop Clustering:** The `PriorityVector` initialization logic explicitly enforces a strong linear gradient from Surface (High Priority) to Center (Low Priority). Since lower priority plies are dropped first, this guarantees drops will cluster at the center.

---

## 2. Detailed Findings

### 2.1 Symmetry Struggle (CONFIRMED)
*   **Mechanism:** The `_smart_mutate` function is designed to fix target count violations by directly modifying a gene.
*   **The Bug:** Unlike the standard `_mutate` function, `_smart_mutate` **does not check** `self.config.symmetry_enforced`.
*   **Evidence:**
    *   Test Script: `tests/debug_smart_mutation.py`
    *   Result: `SUCCESS: Symmetry broken by Smart Mutation!`
    *   Scenario: Changing index `0` did not update index `N-1`.
*   **Impact:**
    *   The GA finds a symmetric solution.
    *   Smart Mutation kicks in to fix a count deficit.
    *   It fixes the count but breaks symmetry.
    *   The next generation's repair mechanism (or selection pressure) fixes symmetry but might undo the count fix.
    *   **Result:** Stagnation and slow convergence.

### 2.2 Drop Clustering (CONFIRMED)
*   **Mechanism:** `core/matrix_model.py` -> `PriorityVector.center_out`
*   **The Logic:**
    ```python
    positions = np.linspace(1.0, 0.0, half_size)  # 1.0 at surface, 0.0 at center
    values = core_priority + span * positions
    ```
*   **Result:**
    *   Surface Priority: ~1.0 (Drop Last)
    *   Center Priority: ~0.1 (Drop First)
*   **Observation:** This is not a "bug" in the code, but a **design choice** that is working *too well*. The initialization biases the population so heavily towards center drops that the `staggering_penalty` (soft constraint) struggles to overcome it.
*   **Symmetry Mode Effect:** In "Hemi-Helix" mode, this effect is amplified because the "center" is a single point (or pair) in the half-vector, making the gradient very focused.

---

## 3. Recommendations for Research Agent

### 3.1 Fix Smart Mutation
**Priority:** Critical (Must Fix)
**Action:** Modify `solver/ga_engine.py`:
```python
def _apply_smart_mutation(self, genome, violation_info):
    # ... existing logic ...
    genome.master_angles[target_idx] = np.int8(angle_deficit)
    
    # ADD THIS:
    if self.config.symmetry_enforced:
        n = len(genome.master_angles)
        mirror_idx = n - 1 - target_idx
        # Only update mirror if it is NOT locked (or if we want to force symmetry over locks)
        # Assuming locks are symmetric, we should update it.
        # If using fixed_genes, check if mirror is free.
        if self.has_constraints: 
             if self.fixed_genes[mirror_idx] == -1:
                 genome.master_angles[mirror_idx] = np.int8(angle_deficit)
        else:
             genome.master_angles[mirror_idx] = np.int8(angle_deficit)
```

### 3.2 Alleviate Drop Clustering
**Priority:** Medium (Tuning)
**Options:**
1.  **Flatten the Gradient:** Change `PriorityVector` initialization to use a flatter slope (e.g., 0.8 to 0.6) so the "Center" isn't so drastically weaker than the "Surface".
2.  **Randomize Core:** Keep Surface high (1.0), but initialize the Core (indices 1 to N-2) with *uniform random* values instead of a linear gradient. This would allow the GA to discover stagger patterns from the start.
3.  **Boost Staggering Penalty:** Increase `staggering_weight` in `SolverConfiguration`.

### 3.3 Verify `_restore_locks`
**Observation:** `_restore_locks` only restores *user locks*. It does not enforce symmetry on free genes. This is correct behavior (symmetry is handled by the mutation operators), but relies on the operators being correct (which `_smart_mutate` was not).

---

## 4. Conclusion
The "Symmetry Struggle" is a verified bug in the Smart Mutation logic. Fixing this should yield immediate performance gains. The "Drop Clustering" is a behavior of the initialization strategy; switching to a "Random Core" initialization is recommended if staggering is a priority.
