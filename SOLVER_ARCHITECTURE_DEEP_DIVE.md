# Solver Architecture Deep Dive

This document traces every moving part of the “Master Ply + Priority Vector” solver so a new engineer can re‑implement it from scratch. Source references are to `core/matrix_model.py`, `solver/topology.py`, `solver/ga_engine.py`, and `solver/fitness_vectorized.py`.

---

## Chapter 1: Data Structures (The DNA)

### MasterSequence
- Representation: `angles: np.ndarray[int8]` (length = max plies), each entry ∈ {0, 90, 45, -45}. Validated on construction.
- Locks: `fixed_mask: np.ndarray[bool]` parallel to `angles`. `True` means user-locked/immutable. Built via `from_fixed_genes` (legacy -1 free, 0/1/2/3 codes) or `from_blueprint` (panel locks collapsed).
- Utilities: `mutable_indices = where(~fixed_mask)`, `lock(idx, angle)` enforces consistency. `to_fixed_gene_array` encodes to legacy lock codes.

### PriorityVector
- Representation: `values: np.ndarray[float64]` in [0, 1]. Lower values drop first. Clamped on creation; NaN rejected.
- Surface bias: `apply_surface_bias(surface_priority)` raises the first (and last, if full vector) element to at least `surface_priority` to keep surfaces longest.
- Center-out initializer (`center_out(max_plies, surface_priority, core_priority, symmetry_mode)`):
  - Full mode: `positions = abs(linspace(-1, 1, max_plies))`; priorities = `core + span*positions` (monotone from core to surface).
  - Symmetry mode (Half-Vector): length = ceil(N/2); `positions = linspace(1, 0, half)` so index 0 (outer pair) is highest; last index is center. Stored as half-vector plus `full_size=N`.
- Expansion in symmetry mode: if N even, `[h0...h_{k-1}] -> [h0...h_{k-1}, h_{k-1}...h0]`; if N odd, center is single and not duplicated. Guarantees paired priorities for {i, N-1-i}.

### DualChromosome
- Simple container (`dataclass`) bundling `master_angles: np.ndarray[int8]` and `priority_values: np.ndarray[float64]` for GA evolution. `.copy()` returns deep copies of both arrays.

---

## Chapter 2: Topology Generation (The Body Builder)

Function: `solver/topology.py:generate_topology(master_seq, priority_vec, target_counts)`

1) **Stable Sort / Ranks**  
   - Extract `priorities = priority_vec.values` (half-size if symmetry_mode).  
   - `ordering = argsort(-priorities, kind="stable")` (higher priority kept first).  
   - `ranks = empty_like(ordering); ranks[ordering] = arange(len(priorities))`. Rank 0 = highest priority.

2) **Mask Construction (non-symmetric)**  
   - `counts = array(panel ply counts)` from `target_counts`.  
   - `mask = ranks[None, :] < counts[:, None]`. Each panel keeps the top `count[p]` ranked plies → a boolean drop mask (`True = keep`). This is equivalent to taking a prefix of the priority ordering per panel.

3) **Continuity Proof (subset guarantee)**  
   - Ranks are total order of plies. For any panel A with count `cA` and panel B with count `cB <= cA`, the kept set for B is `{rank < cB}`, which is a subset of `{rank < cA}`. Therefore, once a ply is dropped in a thinner panel it can never reappear in a thicker one (no floating plies). This enforces global continuity by construction.

4) **Symmetry Mode**  
   - Works on half-vector of length `half = ceil(N/2)`.  
   - Compute `ranks` over the half-vector. For each panel, compute `target_pairs = count//2` and optional center ply if `N` odd and count is odd.  
   - Keep mask for symmetric pairs where `rank < target_pairs`; map pair `(i, N-1-i)` to `True` together. If odd center is needed, set the middle index `N//2` to `True`.  
   - Resulting full mask is mirrored pairwise, guaranteeing topological symmetry (paired drops).

5) **Caching**  
   - `_generate_topology_cached` memoizes by bytes of master, priority, counts, and symmetry flag to avoid recomputation in GA loops.

---

## Chapter 3: Evolutionary Engine (The Brain)

Class: `solver/ga_engine.py:HybridAnytimeGeneticOptimizer`

### Initialization
- `_seed_master_angles`: clone `master_template.angles`; randomize only `mutable_indices` (locks preserved). Allowed set = {0, 90, 45, -45}.
- `_seed_priority_vector`: start from `priority_template` (center_out). Add small uniform noise in [-0.05, 0.05], clip to [0,1], then `_enforce_surface_priority` to re-raise surfaces. In symmetry mode, only index 0 represents both surfaces.
- Population: list of `DualChromosome` built from seeded angles + priorities.

### Fitness and Selection (Lexicographic)
- `_calculate_fitness`:
  - Wrap priorities into `PriorityVector` (with symmetry metadata) and `MasterSequence`.
  - Generate mask via `generate_topology`.
  - Call `evaluate_vectorized(..., aggregation="worst")` to get `(hard_score, soft_score)`.
  - Returns tuple `(-hard_score, -soft_score)`. Negative because Python `max` prefers larger numbers; with negatives, smaller penalties become larger (better). Tuple comparison is lexicographic: it compares first element (hard) first, then soft if hard ties.
- Selection: tournament uses `max` over these tuples; elitism keeps best; global best tracked by lexicographic comparison of tuples.

### Crossover
- `_crossover_master`:
  - Symmetry enforced: operate on half-stack; split half at `cut = half//2`; child_half = outer part from parent A, inner from parent B; mirror to full length (`[child_half, reversed(child_half)]`). Preserves symmetry.
  - Non-symmetric: single cut at midpoint; child = `[A[:cut], B[cut:]]`.
- `_crossover_priority`: uniform crossover; random boolean mask chooses per-gene from parent A or B, then clip to [0,1]. Surface bias reapplied later.
- `_crossover` combines master+priority, restores locks on master, enforces surface priority on priorities.

### Mutation
- Random angle mutation (`_mutate` or `_smart_mutate` fallback): choose random mutable index; assign random allowed angle; in symmetry mode, mirrored indices updated; constraints restored afterward.
- Priority mutation: swaps two mutable priority positions, adds small jitter, enforces surface bias.
- Smart mutation (`_smart_mutate` path):
  1. Build topology for current genome.
  2. Compact panels via `_compact_panels`; count actual angles per panel.
  3. Compute deficits = `target_tensor - actual`, zeroing out ignored targets (<0). Choose worst panel (max total deficit) and worst angle deficit.
  4. Map panel deficits back to master genes: `critical_genes = where(mask[panel]==True)`, then intersect with `mutable_indices`. Pick one and set its angle to the deficit angle. This is the “back-projection” from panel violation to master gene responsible for that panel’s plies.

### Repairs (Lamarckian)
- Applied during seeding/evolution if enabled: `repair_contiguity_lamarckian`, `repair_damtol_lamarckian`, `repair_disorientation_lamarckian`. Each edits half-stack then mirrors to preserve symmetry. No repair for grouping/staggering/balance/10%.

---

## Chapter 4: Vectorized Fitness (The Eyes)

Function: `solver/fitness_vectorized.py:evaluate_vectorized`

### Shift-and-Compact
- `_compact_panels(mask, master_angles)`:
  - Input: `mask[p,i]=True` if ply i survives in panel p.
  - Stable sort drops: `sort_idx = argsort(~mask, axis=1, kind="stable")` pushes dropped plies to the right while preserving order of kept plies.
  - `compacted = take_along_axis(master, sort_idx)`; `valid_mask = arange(width) < counts` where `counts = mask.sum(axis=1)`.
  - Purpose: operate only on physically present plies; dropped plies are removed so adjacency rules see real neighbors.

### Kernels
- **Symmetry** `_panel_symmetry_penalty`: for each panel length L = counts[p], compare `compacted[p,i]` with `compacted[p,L-1-i]`; penalty = mismatches count.
- **Balance** `_balance_penalty`: `abs(sum(compacted==45) - sum(compacted==-45))` per panel over valid_mask.
- **Contiguity** `_contiguity_overage`: run-length of identical angles along compacted row; penalty = `max_run - limit` clipped ≥0.
- **Disorientation** `_disorientation_violations`: `violations = sum(|angle[i]-angle[i-1]| > limit)` over valid neighbors.
- **10% Rule** `_ten_percent_penalty`: `min_required = ceil(count * fraction)`; penalty = Σ shortfalls across {0,90,45,-45}.
- **Grouping** `_grouping_penalty`: build `is_p45/is_m45` over valid plies; shift left/right (padding False); paired if +45 has adjacent -45 (or vice versa); penalty = unpaired count. Compaction removes dropped plies, so adjacency is across real neighbors.
- **Staggering** `_staggering_penalty`: slide window of size 3 over the raw drop mask (not compacted); if window has >1 drop, add `(drops-1)^2` to panel penalty. Uses explicit loops (Numba-friendly).
- **Target Counts** `_target_count_penalty`: for each panel and angle index, if `target >= 0` count actual occurrences in valid_mask; penalty += `(actual - target)^2`. Targets <0 are ignored.

### Aggregation and Weights
- Weights from `SolverConfiguration.to_array()` (symmetry, balance, 10%, disorientation, contiguity, target, grouping, staggering), default 1.0 when enabled.
- Hard panel penalties = weighted sum of symmetry, balance, 10%, disorientation, contiguity, target. Soft panel penalties = weighted sum of grouping, staggering.
- Aggregation: `worst` (default) = max across panels; alternatives: mean, sum.
- Returns `(hard_score, soft_score, details)`; lexicographic fitness = `(-hard, -soft)` in GA.

---

## Chapter 5: Missing / Broken Pieces (Critical Gap Analysis)

- **Damage Tolerance (outer ply ≠ 0°)**: Only enforced by `repair_damtol_lamarckian`; **no term in `evaluate_vectorized`** and no weight/index in `SolverConfiguration`. Should add a `_damtol_penalty` (e.g., `1[outer==0]` per panel or global) to the hard bucket and a config weight, plus expose flag in `RuleConfig`.

- **Max Stopping**: No implementation in topology, fitness, or repairs. If needed, define a penalty on excessive consecutive drops or surface-stopping depth and include in soft or hard bucket.

- **Delta-N (adjacent panel thickness difference)**: Not implemented. Should be added either in topology (reject counts violating Δ) or as a fitness term comparing consecutive panel `counts` (e.g., `max(0, |count[p]-count[p+1]| - limit)`).

- **Covering**: No explicit rule. If required, define coverage metric (e.g., ensure all angles present in each panel) and add to hard/soft scoring.

- **Internal/Global Continuity Scoring**: While topology guarantees subset property, there is no explicit fitness/validator term in GA for arbitrary masks. If external masks are allowed, add a continuity check in fitness or pre-validate masks.

- **Staggering Bias for Thin Panels**: Current staggering uses full mask length; false penalties appear when panels are thin (long trailing False). To fix, limit sliding window to the first `counts[p]` plies or apply window on compacted drops.

---

## Appendix: Code Snippets (for re-implementation)

Topology ranks and mask:
```python
ordering = np.argsort(-priorities, kind="stable")
ranks = np.empty_like(ordering)
ranks[ordering] = np.arange(len(priorities))
mask = ranks[None, :] < counts[:, None]  # True = keep
```

Lexicographic fitness tuple:
```python
hard, soft, details = evaluate_vectorized(...)
return (-hard, -soft)  # Python max() prefers lower penalties
```

Smart mutation back-projection:
```python
mask = generate_topology(master_seq, priority_vec, panel_counts)
compacted, valid_mask, counts = _compact_panels(mask, master_angles)
actual = ((compacted == angle) & valid_mask).sum(axis=1)
deficit = np.clip(target_tensor - actual, 0, None)
critical_genes = np.where(mask[worst_panel])[0]
critical_mutable = np.intersect1d(critical_genes, mutable_indices)
master_angles[np.random.choice(critical_mutable)] = deficit_angle
```

Grouping adjacency:
```python
is_p45 = (compacted == 45) & valid_mask
is_m45 = (compacted == -45) & valid_mask
has_m45_left = np.zeros_like(is_m45); has_m45_left[:,1:] = is_m45[:,:-1]
has_m45_right = np.zeros_like(is_m45); has_m45_right[:,:-1] = is_m45[:,1:]
p45_paired = is_p45 & (has_m45_left | has_m45_right)
unpaired = (is_p45 & ~p45_paired).sum(axis=1) + (is_m45 & ~(is_m45 & (has_p45_left | has_p45_right))).sum(axis=1)
```

Staggering window (current):
```python
for i in range(width - 2):
    drop_count = 0
    for j in range(3):
        drop_count += (not mask[p, i + j])
    if drop_count > 1:
        penalties[p] += (drop_count - 1) ** 2
```

Damage Tolerance repair:
```python
if full_stack[0] == PLY_0:
    swap_idx = next((i for i in range(1, half_n) if full_stack[i] != PLY_0), -1)
    if swap_idx != -1:
        full_stack[0], full_stack[swap_idx] = full_stack[swap_idx], full_stack[0]
        full_stack[-1] = full_stack[0]
        full_stack[n_total-1-swap_idx] = full_stack[swap_idx]
```
