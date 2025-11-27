# Enhanced Logging - Granular Penalty Breakdown

## 📋 Summary

Implemented granular penalty breakdown logging in the optimizer to provide detailed visibility into which specific rules are causing penalties during optimization.

## 🎯 Problem Statement

Previously, the optimizer logged only aggregated scores like:
```
Gen 125: IMPROVEMENT! Hard=2.00, Soft=36.00
```

This was insufficient for debugging because it didn't indicate **which** specific rule was causing penalties:
- Is the Hard penalty from Balance or Disorientation?
- Is the Soft penalty mostly from Staggering or Grouping?

## ✅ Solution

### 1. Fitness Details Preservation (ga_engine.py)

#### A. Storing Details (lines 563-566)

The `HybridAnytimeGeneticOptimizer._calculate_fitness` method stores detailed penalty information in `genome._fitness_details`:

```python
# Store details for debugging
if not hasattr(genome, '_fitness_details'):
    genome._fitness_details = {}
genome._fitness_details = details
```

The `details` dictionary is returned by `evaluate_vectorized` and contains all individual penalty components.

#### B. Preserving Details During Copy (lines 361-366) - CRITICAL FIX

Updated `DualChromosome.copy()` to preserve `_fitness_details` when copying genomes:

```python
def copy(self) -> "DualChromosome":
    new_genome = DualChromosome(self.master_angles.copy(), self.priority_values.copy())
    # Preserve fitness details if they exist
    if hasattr(self, '_fitness_details'):
        new_genome._fitness_details = self._fitness_details.copy()
    return new_genome
```

This ensures that when the best genome is copied (e.g., during elitism), its fitness details are preserved and available for logging.

### 2. Enhanced Logging (ui/worker_anytime.py)

#### A. Updated Log Message (lines 174-184)

Modified the improvement logging to include granular breakdown:

```python
# Extract granular penalty breakdown from fitness details
breakdown = self._format_penalty_breakdown(best)

self.log_message.emit(
    f"Gen {self._generation}: IMPROVEMENT! "
    f"Hard={hard_penalty:.2f}, Soft={soft_penalty:.2f} {breakdown}"
)
```

#### B. Added Helper Method (lines 266-326)

Implemented `_format_penalty_breakdown` method that:
- Extracts non-zero penalties from `genome._fitness_details`
- Maps internal penalty names to short, human-readable codes
- Handles both scalar and array penalty values (using max for arrays)
- Filters out zero or near-zero penalties (threshold: 0.01)
- Formats output as compact, readable strings

**Penalty Code Mapping:**

| Category | Internal Name | Short Code |
|----------|--------------|------------|
| **Hard Penalties** |
| | `balance_penalty` | `Bal` |
| | `symmetry_penalty` | `Sym` |
| | `ten_percent_penalty` | `10%` |
| | `disorientation_violations` | `Dis` |
| | `contiguity_overage` | `Con` |
| | `target_count_penalty` | `Tgt` |
| | `damtol_penalty` | `Dam` |
| | `covering_penalty` | `Cov` |
| | `delta_n_penalty` | `ΔN` |
| **Soft Penalties** |
| | `grouping_penalty` | `Grp` |
| | `staggering_penalty` | `Stg` |

## 📊 Example Output

### Before:
```
Gen 125: IMPROVEMENT! Hard=10.50, Soft=36.00
```

### After:
```
Gen 125: IMPROVEMENT! Hard=10.50, Soft=36.00 [Hard: Bal=2.0, Tgt=8.5] [Soft: Grp=12.5, Stg=24.0]
```

Now you can immediately see that:
- Hard penalty (10.5) comes from Balance (2.0) and Target Counts (8.5)
- Soft penalty (36.0) comes from Grouping (12.5) and Staggering (24.0)

## 🧪 Testing

Created comprehensive test suite in `test_granular_logging.py`:

✅ Tests correct formatting of penalty breakdown
✅ Tests handling of empty fitness details
✅ Tests filtering of zero penalties
✅ Tests max aggregation for array-valued penalties
✅ All tests pass successfully

**Test Output:**
```
============================================================
GRANULAR PENALTY BREAKDOWN TEST
============================================================
Breakdown: [Hard: Bal=2.0, Tgt=8.5] [Soft: Grp=12.5, Stg=24.0]

✓ All assertions passed!
✓ Empty details test passed!
✓ All-zero penalties test passed!

============================================================
Example log message with breakdown:
============================================================
Gen 125: IMPROVEMENT! Hard=10.50, Soft=36.00 [Hard: Bal=2.0, Tgt=8.5] [Soft: Grp=12.5, Stg=24.0]

All tests passed! ✓
```

## 🔍 Technical Details

### Fitness Details Structure

The `details` dictionary returned by `evaluate_vectorized` (solver/fitness_vectorized.py:644-660):

```python
details = {
    "hard_score": hard_score,              # float scalar
    "soft_score": soft_score,              # float scalar
    "symmetry_penalty": sym_pen,           # np.ndarray per-panel
    "balance_penalty": bal_pen,            # np.ndarray per-panel
    "ten_percent_penalty": ten_pen,        # np.ndarray per-panel
    "disorientation_violations": dis_viol, # np.ndarray per-panel
    "contiguity_overage": con_over,        # np.ndarray per-panel
    "target_count_penalty": tgt_pen,       # np.ndarray per-panel
    "grouping_penalty": grp_pen,           # np.ndarray per-panel
    "staggering_penalty": stg_pen,         # np.ndarray per-panel
    "damtol_penalty": dam_pen,             # np.ndarray per-panel
    "covering_penalty": cov_pen,           # np.ndarray per-panel
    "delta_n_penalty": del_pen,            # np.ndarray (panel transitions)
    "panel_counts": counts,                # np.ndarray per-panel
}
```

### Array Aggregation Strategy

For array-valued penalties (per-panel penalties), the formatter uses `np.max()` to extract the worst-case value. This is consistent with the `aggregation="worst"` strategy used in fitness evaluation (solver/ga_engine.py:560).

## 📁 Files Modified

1. **solver/ga_engine.py**
   - Updated `DualChromosome.copy()` to preserve `_fitness_details` (lines 361-366)
   - This ensures fitness details are maintained when genomes are copied

2. **ui/worker_anytime.py**
   - Updated log message to include penalty breakdown (lines 174-184)
   - Added `_format_penalty_breakdown` helper method (lines 266-326)

3. **test_granular_logging.py** (NEW)
   - Comprehensive unit test suite for penalty breakdown formatting

4. **test_granular_logging_integration.py** (NEW)
   - End-to-end integration test demonstrating complete flow

## 🚀 Benefits

1. **Debugging Efficiency**: Instantly identify which rules are violated
2. **Optimization Insight**: Track how individual penalties evolve over generations
3. **Rule Tuning**: Understand which constraints dominate the search
4. **Validation**: Verify that penalty weights are behaving as expected

## 📝 Notes

- Zero or near-zero penalties (< 0.01) are automatically filtered out to reduce noise
- The breakdown only appears when there's an improvement (solution_found event)
- Fitness details are preserved in `genome._fitness_details` throughout the optimization
- The implementation is non-intrusive and doesn't affect performance
