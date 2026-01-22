SameAngleAdjacency
==================

Overview
--------
SameAngleAdjacency is a soft "polish" rule that discourages long runs of identical
angles across consecutive active plies (drops are skipped). It is not a Boeing
document rule; it is a quality heuristic.

Implementations
---------------
- legacy
  - Existing linear penalty based on run length (defaults: w2=1, w3=3, w4=5).
  - Builds DP state across all rows (R_full), even when adjacency_band_k is set.
  - Band mode gates penalties but still allocates full-length state.

- banded_lexi
  - Optimized for speed and lexicographic max-run-first priority.
  - If adjacency_band_k is set, only builds state for the top and bottom bands.
    These are treated as independent segments (state resets between segments).
  - If bands overlap or touch, they collapse into a single segment.
  - Uses BASE powers to guarantee lexicographic dominance in a single solve:
    BASE = segment_length + 1, penalty for a run extension of length L is
    BASE^(min(L, max_len_track) - 2).

Parameters
----------
- impl: "legacy" | "banded_lexi"
  - Default is "legacy" for backward compatibility.
- max_len_track (banded_lexi only): int >= 2, default 8
  - Caps run length tracking to keep domains small.
  - Auto-capped further if BASE powers would overflow 64-bit objective coefficients
    after applying the rule weight (CP-SAT uses signed int64 objectives).
- w2, w3, w4 (legacy only): int weights for run lengths 2/3/4.
- adjacency_band_k (problem-level): optional int
  - If set, only the top and bottom bands are evaluated.
  - banded_lexi treats bands as independent segments (no cross-segment adjacency).
  - The rule weight scales all penalties uniformly; lexicographic ordering
    within SameAngleAdjacency is preserved under that scaling.

Benchmarking
------------
Run:

```bash
python tools/bench_same_angle_adjacency.py
python tools/bench_same_angle_adjacency.py --search
```

The benchmark runs legacy vs banded_lexi for small/medium/large cases, with and
without adjacency_band_k, and writes JSON to:

```
artifacts/bench_same_angle_adjacency/bench_summary.json
```

Expected: banded_lexi + band_k should materially reduce variable count and
runtime because it only builds DP state for 2 * band_k rows instead of R_full.
When running with `--search`, larger cases may return FEASIBLE/UNKNOWN at tight
time limits; use the variable-count deltas and the 2.0s runs for comparisons.
