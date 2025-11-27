# Rules Audit Report

Scope: solver/fitness_vectorized.py, solver/ga_engine.py, core/matrix_model.py. Focused on how each rule is computed, where it is enforced (score vs. repair vs. construction), weights, and defects tied to the observed symptoms.

## Evaluation Plumbing
- Hard/soft split lives in `solver/fitness_vectorized.py:evaluate_vectorized` (lines 399-512). `hard_score` and `soft_score` are computed per panel then aggregated with `agg_func` (default `np.max`, i.e., worst panel). Fitness consumers (e.g., `HybridAnytimeGeneticOptimizer._calculate_fitness`) compare tuples `(-hard, -soft)`, so soft is only seen once hard is tied.
- Weights come from `core/matrix_model.SolverConfiguration` (array order: symmetry, balance, 10%, disorientation, contiguity, target counts, grouping, staggering), defaulting to 1.0 if enabled.
- Construction/topology: `solver.ga_engine.HybridAnytimeGeneticOptimizer._calculate_fitness` builds masks via `generate_topology` (panels are always subsets of the master and respect priority ordering).
- Repairs (Lamarckian) used in GA loops: `repair_contiguity_lamarckian` (contiguity), `repair_disorientation_lamarckian` (disorientation), `repair_damtol_lamarckian` (outer ply not 0°). No repair exists for grouping/staggering/10%/balance.

## Rule-by-Rule Findings

1) **Symmetry**  
- Code: `solver/fitness_vectorized.py:_panel_symmetry_penalty` (lines 355-396).  
- Logic: For each panel, `mismatches = Σ 1[panel[i] != panel[L-1-i]]` over `i < L/2`.  
- Enforcement: Hard bucket in `evaluate_vectorized` (lines 464-506); weight `w_sym` (default 1). Also enforced by construction in GA when `config.symmetry_enforced` (seeding, crossover, mutation mirror). Topology generation in symmetry mode drops ply pairs. No repair function beyond mirroring in repairs that edit half-stacks.  
- Flaws: None observed; note aggregation is “worst panel”.

2) **Balance**  
- Code: `solver/fitness_vectorized.py:_balance_penalty` (lines 85-93).  
- Logic: `abs(count(+45) - count(-45))` per panel on compacted stacks.  
- Enforcement: Hard bucket; weight `w_bal` (default 1). No repair or construction safeguard beyond initial seeding symmetry.  
- Flaws: None obvious.

3) **Contiguity**  
- Code: `_contiguity_overage` (lines 11-64).  
- Logic: Run-length of identical angles on compacted stack; penalty `max_run - limit` clipped to ≥0.  
- Enforcement: Hard bucket; weight `w_con` (default 1). Lamarckian repair `solver/repair.py:repair_contiguity_lamarckian` (lines 5-51) applied during GA seeding/evolution when `max_contiguity>0`. Not enforced in topology itself.  
- Flaws: None in formula; aggregation is worst-panel sum of hard components.

4) **Disorientation**  
- Code: `_disorientation_violations` (lines 68-81).  
- Logic: `violations = Σ 1[|angle[i]-angle[i-1]| > disorientation_limit]` across valid neighbors.  
- Enforcement: Hard bucket; weight `w_dis` (default 1). Lamarckian repair `repair_disorientation_lamarckian` (lines 103-150). GA disables by setting limit to 1e6 when rule off.  
- Flaws: None observed.

5) **10% Rule**  
- Code: `_ten_percent_penalty` (lines 96-117).  
- Logic: `min_required = ceil(total_valid * fraction)`; penalty is sum of shortfalls across {0,90,45,-45}.  
- Enforcement: Hard bucket; weight `w_10p` (default 1). No repair/topology support.  
- Flaws: None in computation.

6) **Damage Tolerance (outer ply ≠ 0°)**  
- Code: Lamarckian repair `solver/repair.py:repair_damtol_lamarckian` (lines 53-78) swaps outer 0° with nearest non-0 in half-stack and mirrors.  
- Logic: Construction/repair only; **no term in `evaluate_vectorized`** and **no weight in `SolverConfiguration`**. GA `calculate_fitness` / `_calculate_fitness` never checks for violations post-repair.  
- Enforcement: Repair-only when `config.damtol_rule` true; not scored; not in topology.  
- Flaw (critical, matches Symptom 1): A stack can fail DamTol (0/100) yet keep high fitness because the penalty is missing from hard_score; if repair is bypassed or undone later, it is invisible to scoring.

7) **Grouping (±45 pairing)**  
- Code: `_grouping_penalty` (lines 119-175).  
- Logic: Identify ±45 plies on compacted stacks; unpaired if no opposite-angle neighbor on either side; penalty = unpaired count. Bit-shift adjacency uses zero padding and valid_mask, so dropped plies (removed by compaction) do not block pairing.  
- Enforcement: Soft bucket; weight `w_grp` (default 1); no repair; not in topology.  
- Flaws: None in adjacency logic—the compaction means neighbors across dropped plies are checked correctly. Soft objective only influences selection when hard ties occur.

8) **Staggering (drop clustering)**  
- Code: `_staggering_penalty` (lines 178-225).  
- Logic: Slide window of size 3 over raw drop mask; add `(drop_count-1)^2` when window has >1 drop.  
- Enforcement: Soft bucket; weight `w_stg` (default 1); no repair/topology hook.  
- Flaw (likely driver of Symptom 2): Uses the full mask width, **ignoring panel `counts`**, so thin panels (few kept plies) have long trailing False regions that create dense drop windows and large penalties even when drops are perfectly tapered. This makes staggering perpetually “failing” as a soft metric.

9) **Guide-Based Design (panels are subsets of the master)**  
- Code: `solver/ga_engine.HybridAnytimeGeneticOptimizer._calculate_fitness` calls `generate_topology` (lines ~526-575) with `MasterSequence` and `PriorityVector`.  
- Logic: Mask is built by ranking priorities; `mask = ranks < count` per panel ⇒ every panel is a prefix of the same priority ordering, guaranteeing subset-of-master.  
- Enforcement: By construction/topology only; not scored; no weight.  
- Flaws: None inside topology; if a custom mask bypasses `generate_topology`, rule is unenforced.

10) **Global Continuity (no floating plies across panels)**  
- Code: Same topology path as above enforces monotonic dropping (a ply once dropped never reappears). `core/matrix_model.check_ply_continuity` (lines 628-669) validates adjacent panels have identical locked orientations when both present.  
- Enforcement: Construction via `generate_topology`; validation via `MatrixBlueprint.validate` (not used in GA fitness). Not part of hard_score/soft_score.  
- Flaws: If external masks bypass topology/validate, no scoring catch.

11) **Leaf-In Drop Strategy**  
- Code: `core/matrix_model.PriorityVector.center_out` (lines 174-222) produces priorities highest at surfaces, lowest at core; GA seeds priority_template with it (`HybridAnytimeGeneticOptimizer.__init__`, lines ~87-118) and re-applies `_enforce_surface_priority` (lines ~596-620).  
- Logic: Lower-priority (inner) plies drop first; surfaces retained longest.  
- Enforcement: Construction bias only; not scored; mutations can shuffle inner priorities though surfaces remain high.  
- Flaws: No explicit metric; priority mutations can erode “strict” leaf-in ordering except at surfaces.

12) **Max Stopping**  
- Status: **Not implemented** in the inspected files. No formula, weight, repair, or topology constraint detected.  
- Flaw: Rule untracked; cannot influence fitness or repairs.

13) **Covering**  
- Status: **Not implemented** in the inspected files. No computation or enforcement.  
- Flaw: Entirely absent from scoring/repairs/topology.

14) **Delta-N (adjacent panel thickness difference)**  
- Status: **Not implemented** in these files. No check on ply-count deltas between panels.  
- Flaw: Rule absent; aggressive tapers are unchecked.

15) **Internal Continuity**  
- Code: `core/matrix_model.check_ply_continuity` (lines 628-669) used by `MatrixBlueprint.validate`. Ensures `grid[i,p] == grid[i,p+1]` when both cells are defined/not dropped.  
- Enforcement: Validation only (UI/pre-flight); not in `evaluate_vectorized`, not repaired, not in topology scoring.  
- Flaw: Optimizer runs can produce discontinuous user-specified masks without penalty unless validation is called externally.

## Target Count Sentinel Check
- `build_target_tensor` (lines 286-335) encodes 0/missing targets as `-1`; `_target_count_penalty` (lines 228-283) skips any target `<0`; `_identify_violations` in GA also zeroes out inactive targets. **`-1` targets are correctly ignored.**

## Key Diagnoses
- Damage Tolerance is repair-only and missing from `hard_score`, explaining “0/100 but fitness ~86”. Add a `_damtol_penalty` to the hard bucket or force post-repair validation.  
- Staggering penalty scans the entire master-length mask, causing inflated soft penalties for thin panels; limiting the window to `counts[panel]` (physical plies) should fix persistent failures.  
- Grouping logic is sound; its “failure” likely stems from the tuple fitness ordering (soft ignored until hard ties) rather than a logic bug.

