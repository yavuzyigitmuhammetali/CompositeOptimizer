# CP-SAT Solver Tuning Reference (CompositeOptimizer)

Last updated: 2026-02-10
Status: Documentation-only. Runtime tuning code is intentionally rolled back.

## 1) Purpose of this document

This file is the technical reference for CP-SAT tuning decisions we discussed, without applying any solver-behavior changes in code yet.

Goals:

1. Explain every relevant parameter in simple but exact terms.
2. Preserve all trade-offs and failure modes before implementation.
3. Provide a repeatable benchmark method so future tuning decisions are evidence-based.
4. Keep official references in one place.

Non-goals:

- This document does **not** modify solver behavior.
- This document does **not** replace OR-Tools official docs.
- This document does **not** claim any preset is universally optimal.

---

## 2) Context in CompositeOptimizer

For this project, CP-SAT is used to optimize laminate stacking under multiple competing rules. Real workloads can become hard because:

- many boolean placement decisions,
- several adjacency and sequence-sensitive rules,
- lexicographic / weighted objective combinations,
- potential conflict between rules (e.g., coupling-style preferences vs disorientation restrictions).

Because of this, performance is controlled by **both** model quality and search configuration. This document covers only the second part (search configuration).

---

## 3) CP-SAT tuning mental model (practical)

Think in three layers:

### Layer A — Capacity (workers + time limits)
- How much parallel search budget exists.
- Main knobs: `num_search_workers`, `max_time_in_seconds`, `max_deterministic_time`.

### Layer B — Portfolio shape (which search flavors run)
- Which strategy workers are allowed/disallowed.
- Main knobs: `subsolvers`, `extra_subsolvers`, `ignore_subsolvers`.

### Layer C — Coordination policy (how workers collaborate)
- How workers are synchronized and how hints are consumed.
- Main knobs: `interleave_search`, `shared_tree_num_workers`, hint/LNS controls.

Most of these knobs do **not** alter mathematical constraints. They alter search behavior, incumbent discovery speed, and bound progression.

---

## 4) Parameter reference (full detail)

This section covers all parameters we discussed in code/API design.

## 4.1 Boolean parameters

### 4.1.1 `interleave_search` (default: `false`)

**Type:** `bool`  
**Where defined:** `sat_parameters.proto`  
**What it does:** runs major search strategies in synchronized batches instead of letting each worker run independently for long stretches.

**Potential benefits**
- More stable cross-run behavior in some portfolios.
- Better “fairness” between strategy families.
- Can improve hard-instance robustness when one strategy alone would dominate too early.

**Potential downsides**
- Synchronization overhead.
- Can reduce raw speed on small/easy instances where one strategy would have solved fast.

**When to try**
- Medium/large hard optimization instances with many workers.
- Cases where default portfolio oscillates in quality across runs.

**When to avoid**
- Very small models.
- Strict low-latency cases with 1–2 workers.

---

### 4.1.2 `repair_hint` (default: `false`)

**Type:** `bool`  
**What it does:** before normal search, CP-SAT tries to repair the provided hint solution up to a conflict budget (`hint_conflict_limit`).

**Potential benefits**
- Fast convergence if hint is close to feasible and near-optimal.
- Useful in re-optimization loops or neighborhood-style repeated solves.

**Potential downsides**
- If hint quality is poor, repair phase adds overhead before productive search starts.
- In some multi-worker combinations, stability can degrade depending on model and OR-Tools version.

**Key dependency**
- Strongly tied to `hint_conflict_limit`.

---

### 4.1.3 `fix_variables_to_their_hinted_value` (default: `false`)

**Type:** `bool`  
**What it does:** variables present in the hint are fixed to hinted values.

**Potential benefits**
- Massive reduction in search space if hint is known-good.
- Can dramatically speed up “validate this candidate” style tasks.

**Potential downsides**
- Wrong hint values can make the model infeasible.
- Even if feasible, can block better solutions.

**Use pattern**
- Best as a controlled diagnostic knob, not default production behavior.

---

### 4.1.4 `use_lns_only` (default: `false`)

**Type:** `bool`  
**What it does:** disables non-LNS global workers and keeps only LNS improvement workers.

**Potential benefits**
- Good for polishing around a strong incumbent.
- Can reduce wasted global exploration when a high-quality feasible is already known.

**Potential downsides**
- Weaker global diversification.
- Can stall if incumbent quality is poor or neighborhood design is not helpful.

**Use pattern**
- Late-stage polish mode, not initial feasibility mode.

---

### 4.1.5 `diversify_lns_params` (default: `false`)

**Type:** `bool`  
**What it does:** enables additional LNS workers with varied internal parameters.

**Potential benefits**
- Better neighborhood diversity.
- Improved chance to escape local minima on large objective-heavy problems.

**Potential downsides**
- More worker orchestration overhead.
- Gains are instance-dependent.

**Use pattern**
- More useful with enough workers and non-trivial search horizons.

---

## 4.2 Integer parameters

### 4.2.1 `num_search_workers` (default: `0`)

**Type:** `int`  
**What it does:** controls number of parallel search workers.

`0` means solver-selected default.

**Potential benefits**
- Usually largest direct speed lever.
- Enables portfolio diversity in parallel.

**Potential downsides**
- More workers can increase nondeterministic wall-time variance.
- Oversubscription can hurt on thermally constrained machines.
- Some parameter combinations are less stable at high worker counts.

**Practical guidance**
- Start from physical core count and benchmark.
- Cap for thermal stability on laptops.

---

### 4.2.2 `shared_tree_num_workers` (default: `-1`)

**Type:** `int`  
**What it does:** number of workers allocated to shared-tree search.

`-1` = solver heuristic.

**Potential benefits**
- Reduces duplicate subtree exploration.
- Can improve objective bound communication efficiency.

**Potential downsides**
- Too many shared-tree workers can reduce portfolio diversity.
- Not always beneficial on easier instances.

**Interaction**
- Most relevant when `num_search_workers` is sufficiently high.

---

### 4.2.3 `hint_conflict_limit` (default: `10`)

**Type:** `int`  
**What it does:** conflict budget during hint exploitation/repair phase.

**Low values**
- Fast fallback to regular search.
- Less wasted time on bad hints.

**High values**
- More commitment to hint repair.
- Better when hints are consistently high quality.

---

## 4.3 Float parameters

### 4.3.1 `max_time_in_seconds` (default: `inf`)

**Type:** `float`  
**What it does:** hard wall-clock budget for the solve call.

**Use**
- Production SLA guardrail.
- Comparable experiments when system load is controlled.

**Caution**
- Wall-clock is sensitive to machine noise and thermal throttling.

---

### 4.3.2 `max_deterministic_time` (default: `inf`)

**Type:** `float`  
**What it does:** deterministic budget used by solver internals for more reproducible search effort accounting.

**Use**
- Better A/B fairness across machine temperature/load variation.
- Useful when wall-clock is noisy (e.g., laptop thermal drift).

**Caution**
- Deterministic time is not equal to seconds; interpret relative to your benchmarks.

---

## 4.4 List parameters (portfolio composition)

### 4.4.1 `subsolvers`

**Type:** `list[string]`  
**Meaning:** explicit full list of major strategy workers. Order matters.

**Use carefully**
- Replaces solver’s natural selection behavior.
- Strong control, strong risk.

---

### 4.4.2 `extra_subsolvers`

**Type:** `list[string]`  
**Meaning:** prepend additional worker types to baseline portfolio.

**Preferred first step**
- Safer than fully overriding `subsolvers`.
- Lets you bias portfolio without fully replacing it.

---

### 4.4.3 `ignore_subsolvers`

**Type:** `list[string]`  
**Meaning:** filter out worker names/patterns (supports glob patterns in OR-Tools semantics).

**Use**
- Remove known expensive or low-value strategies for your model family.

---

## 4.5 `num_workers` vs `num_search_workers` nuance

Both fields exist in schema and can cause confusion.

- `num_workers` appears as primary thread count in many docs/comments.
- `num_search_workers` remains widely used in APIs/examples.

Project recommendation:

1. Expose one canonical external field in your API.
2. Internally map aliases safely.
3. Never set conflicting values silently.

---

## 5) Subsolver catalog (what each one is, in plain language)

This section focuses on subsolvers we previously considered in project-level tuning.

## 5.1 LP-level strategies

### `no_lp`
- Emphasis on SAT/CP propagation over LP relaxation.
- Often lighter per-node cost.
- Can miss LP-guided pruning opportunities.

### `default_lp`
- Balanced LP involvement.
- General-purpose baseline for mixed models.

### `max_lp`
- Strong LP usage (higher linearization level, more LP work).
- Often helpful when objective structure is LP-friendly.
- Can be expensive if LP guidance is weak for the given model.

---

## 5.2 Restart / branching style strategies

### `quick_restart`
- Uses quick-restart portfolio search style.
- Good when frequent restart diversification finds incumbents faster.

### `quick_restart_no_lp`
- Same style but with LP reduced.
- Useful when quick restart is good but LP overhead is too high.

### `fixed`
- Uses fixed search branching mode.
- Good only if decision strategy and variable ordering align well with model structure.

### `pseudo_costs`
- Pseudo-cost guided branching with incumbent exploitation.
- Can be strong for some objective topologies; unstable across heterogeneous instances.

### `reduced_costs`
- LP-search/reduced-cost style guidance.
- Can be powerful when reduced costs correlate with true objective direction.

---

## 5.3 Objective-bound focused strategies

### `core`
- Core-guided optimization pathway.
- Often relevant for objective-heavy formulations.

### `objective_lb_search`
- Explicitly targets objective lower-bound search behavior.
- Can improve bound progression.

### `lb_tree_search`
- Lower-bound tree search mode.
- Particularly interesting for hard optimization where bound progression matters.

---

## 5.4 Propagation/probing strategy

### `probing`
- Uses probing/shaving style exploration.
- Can improve pruning depth but adds dedicated work overhead.

---

## 5.5 Additional OR-Tools strategy names (v9.15 family)

The strategy constructor in OR-Tools includes other names beyond the shortlist above, including variants such as:

- `auto`
- `portfolio`, `portfolio_no_lp`, `portfolio_max_lp`
- `core_default_lp`, `core_max_lp`
- `objective_lb_search_no_lp`, `objective_lb_search_max_lp`
- `objective_shaving`, `objective_shaving_no_lp`, `objective_shaving_max_lp`
- `probing_no_lp`, `probing_max_lp`
- `quick_restart_max_lp`
- `lb_tree_search_no_lp`
- `fixed_no_lp`, `fixed_max_lp`
- `max_lp_sym`
- `max_hs`
- `shared_tree`
- `variables_shaving`, `variables_shaving_no_lp`, `variables_shaving_max_lp`
- `less_encoding`

Not all are good candidates for first-pass project exposure. Keep public API narrower than solver internals.

---

## 6) Interaction matrix (critical behaviors)

## 6.1 Hints interactions

### `repair_hint` + high workers
- Can increase complexity/instability depending on model family and version.
- Validate carefully before enabling globally.

### `fix_variables_to_their_hinted_value` + imperfect hint
- Can force infeasibility or lock poor incumbent region.
- Use only when hint trust is high.

### `hint_conflict_limit` tuning
- Too low: no real hint usage.
- Too high: solver spends too long on weak hint.

---

## 6.2 Portfolio interactions

### `subsolvers` full override
- Maximum control but maximum regression risk.
- Easy to accidentally remove a strategy that helps a hidden cohort.

### `extra_subsolvers` + `ignore_subsolvers`
- Safer path to nudge portfolio.
- Better for incremental tuning and rollback.

---

## 6.3 Parallel coordination interactions

### `interleave_search` + many workers
- Can improve fairness and reproducibility.
- Can hurt raw speed on small instances due to batch synchronization.

### `shared_tree_num_workers`
- Too low: little benefit.
- Too high: reduced strategy diversity.

---

## 6.4 Time budget interactions

### `max_time_in_seconds`
- Good production limit.
- Bad for micro-benchmark fairness under thermal drift.

### `max_deterministic_time`
- Better for controlled A/B effort comparison.
- Should be used together with fixed benchmark protocol.

---

## 7) Bench methodology (strict, reproducible)

Use this whenever tuning is reconsidered.

## 7.1 Dataset partition

Build stable cohorts:

1. Small-easy
2. Medium-mixed
3. Large-hard
4. Conflict-heavy rule mixes
5. Real user production snapshots

Each cohort should contain enough instances to avoid one-instance bias.

## 7.2 Execution protocol

For each candidate config:

1. Fix machine conditions as much as possible.
2. Run warm-up passes (discarded).
3. Run repeated measured passes per instance.
4. Record:
   - status (`OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `UNKNOWN`)
   - objective value
   - wall-clock
   - deterministic-time-limited results (when used)
   - time-to-first-feasible (if available)

## 7.3 Acceptance criteria

Accept a tuning change only if:

- correctness is unchanged (or intentionally improved),
- objective quality does not regress on protected cohorts,
- median and tail latency improve on target cohorts,
- regressions are documented and intentionally traded off.

---

## 8) Suggested staged re-introduction plan (future)

No code change now. This is future guidance.

### Phase 0 — Baseline lock
- Keep current behavior.
- Collect baseline metrics with frozen benchmark set.

### Phase 1 — Capacity only
- Tune `num_search_workers`.
- Keep portfolio defaults.
- Evaluate thermal sensitivity on laptop vs desktop CI.

### Phase 2 — Coordination
- Trial `interleave_search` and moderate `shared_tree_num_workers`.
- No full `subsolvers` override yet.

### Phase 3 — Portfolio nudging
- Use `extra_subsolvers` and `ignore_subsolvers` first.
- Avoid hard replacement until stable gain is proven.

### Phase 4 — Advanced (optional)
- Evaluate full `subsolvers` definitions and hint/LNS advanced controls.
- Require stricter evidence and rollback plan.

---

## 9) Candidate configuration templates (documentation only)

These are examples for future experiments, not current behavior.

## 9.1 Conservative template

```json
{
  "num_search_workers": 4,
  "max_time_in_seconds": 30
}
```

## 9.2 Balanced parallel template

```json
{
  "num_search_workers": 8,
  "interleave_search": true,
  "shared_tree_num_workers": 3,
  "extra_subsolvers": ["quick_restart", "lb_tree_search"],
  "ignore_subsolvers": ["max_lp"]
}
```

## 9.3 Hint-centric template (high-trust hints only)

```json
{
  "num_search_workers": 1,
  "repair_hint": true,
  "hint_conflict_limit": 50,
  "fix_variables_to_their_hinted_value": false
}
```

---

## 10) Failure modes and diagnostics

## 10.1 “Looks faster on one case, slower overall”

Likely cause:
- overtuning to one instance family.

Action:
- evaluate cohort-level medians and tail percentiles, not single-instance wins.

## 10.2 “Feasible quality got worse”

Likely cause:
- over-aggressive filtering of subsolvers,
- over-constrained hint fixation,
- insufficient diversification.

Action:
- relax `ignore_subsolvers`,
- disable `fix_variables_to_their_hinted_value`,
- reintroduce a broader strategy set.

## 10.3 “Results unstable across runs”

Likely cause:
- high worker nondeterminism,
- thermal throttling on laptop.

Action:
- include deterministic-time comparisons,
- reduce worker count for stability tests,
- run repeated measurements and compare distributions.

## 10.4 “No performance gain despite many knobs”

Likely cause:
- model construction is dominant cost, not search,
- tuning changed search but not bottleneck.

Action:
- profile build-time vs solve-time separately,
- prioritize model-size reductions first.

---

## 11) What was custom vs native in previous experiments

### Native OR-Tools knobs
- All SatParameters above are native CP-SAT fields.

### Product-layer customization (non-native)
- `solver_profile` concepts like `legacy / auto / aggressive`.
- heuristic rules deciding when to apply parameter bundles.
- alias/mapping policy around worker fields.

These should remain separate concepts in design discussions.

---

## 12) Summary decision guidance

If speed is the only immediate goal, start with:

1. `num_search_workers`
2. `interleave_search`
3. moderate `shared_tree_num_workers`
4. small `extra_subsolvers` / `ignore_subsolvers` adjustments

Only move to deeper controls (`subsolvers` full override, aggressive hint constraints, LNS-only modes) after broad benchmark evidence.

---

## 13) Official references

Primary references used for definitions and semantics:

1. OR-Tools SatParameters proto (authoritative parameter fields/defaults/comments):  
   https://github.com/google/or-tools/blob/v9.15/ortools/sat/sat_parameters.proto

2. OR-Tools CP-SAT search strategy builder (`subsolvers` strategy definitions):  
   https://github.com/google/or-tools/blob/v9.15/ortools/sat/cp_model_search.cc

3. CP-SAT solver overview:  
   https://developers.google.com/optimization/cp/cp_solver

4. Time-limit / CP tasks guide:  
   https://developers.google.com/optimization/cp/cp_tasks

5. Generated parameter source view:  
   https://or-tools.github.io/docs/cpp/sat__parameters_8proto_source.html

6. OR-Tools CP-SAT parameters primer (high-level list and examples):  
   https://developers.google.com/optimization/cp/cp_tasks#setting-solver-limits

---

## 14) Compact cheat sheet

| Parameter | Type | Default | Best use | Main risk |
|---|---:|---:|---|---|
| `interleave_search` | bool | false | hard parallel instances | sync overhead |
| `repair_hint` | bool | false | good-quality hints | wasted effort on bad hints |
| `fix_variables_to_their_hinted_value` | bool | false | trusted incumbent locking | infeasibility / quality loss |
| `use_lns_only` | bool | false | late polish around good incumbent | weak global search |
| `diversify_lns_params` | bool | false | larger parallel LNS diversity | extra overhead |
| `num_search_workers` | int | 0 | parallel speed-up | variability / thermal effects |
| `shared_tree_num_workers` | int | -1 | avoid duplicate subtree work | diversity loss |
| `hint_conflict_limit` | int | 10 | tune hint commitment | too low/high harms performance |
| `max_deterministic_time` | float | inf | fair A/B effort limit | misunderstood unit |
| `max_time_in_seconds` | float | inf | production SLA limit | wall-clock noise sensitivity |
| `subsolvers` | list[str] | empty | full portfolio control | brittle if over-constrained |
| `extra_subsolvers` | list[str] | empty | safe incremental portfolio bias | added overhead if too many |
| `ignore_subsolvers` | list[str] | empty | remove known-poor workers | accidental removal of useful worker |
