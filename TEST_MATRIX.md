# Test Matrix (Current State Assessment)

This matrix maps Boeing requirements and user constraints to the current CP-SAT implementation,
indicating whether each rule is implemented, how it is enforced, and where tests cover it.

| Rule / Requirement | Implemented? | Mechanism (code) | Hard / Soft | Test Coverage | Known Gaps / Notes |
| --- | --- | --- | --- | --- | --- |
| Symmetry (mirror about mid-plane) | Yes | `sst/rules/symmetry.py` (`SymmetryRule`) + half-laminate in `sst/solve/problem.py` (`_row_context`, `use_half_laminate`) | Hard + Soft | `tests/test_kernels.py`, `tests/test_integration_solver.py`, `tests/test_solver.py`, `tests/test_rule_modes.py` | Soft weighting is distance-based only; no explicit “near neutral axis” guidance beyond penalty weighting. |
| Balance (+45/-45 counts) | Yes | `sst/rules/balance.py` (`BalanceRule`) | Hard + Soft | `tests/test_kernels.py`, `tests/test_integration_solver.py`, `tests/test_rule_modes.py` | Only balances +45/-45 counts; no soft placement of unbalanced plies near mid-plane. |
| Orientation percentage ranges | Yes | `sst/rules/orientation_percentage.py` (`OrientationPercentageRule`) | Hard + Soft | `tests/test_orientation_percentage_rule.py`, `tests/test_rule_modes.py`, `tests/test_input_validator.py` | Boeing default ratios are not wired; min/max must be configured per run. |
| External plies (surface +/-45) | Yes (parameterized) | `sst/rules/external_plies.py` (`ExternalPliesRule`) | Hard + Soft | `tests/test_integration_solver.py`, `tests/test_rule_modes.py` | `n_surface_plies` (1/2) and `both_surfaces` supported; default enforces top surface only (bottom implied when hard symmetry is enabled). |
| Regular distribution / avoid clustering | Yes (Soft only) | `sst/rules/regular_distribution.py` (`RegularDistributionRule`) | Soft | `tests/test_rule_modes.py`, `tests/test_solver.py` | No hard enforcement; penalty only. |
| Maximum grouping (max consecutive) | Yes | `sst/rules/max_grouping.py` (`MaxGroupingRule`) | Hard (soft not supported; enforced as hard) | `tests/test_infeasibility.py`, `tests/test_integration_solver.py`, `tests/test_rule_modes.py` | Thickness-dependent max-group exceptions not modeled. |
| Buckling placement (45 away from mid-plane) | No | — | — | `tests/test_gaps.py` | No rule or objective for this guidance. |
| Lateral bending stiffness (90 away from mid-plane) | No | — | — | `tests/test_gaps.py` | No rule or objective for this guidance. |
| Coupling guidance (+45/-45 adjacency) | Yes (Soft only) | `sst/rules/coupling.py` (`CouplingRule`) | Soft | `tests/test_rule_modes.py`, `tests/test_scoring.py`, `tests/test_solver.py` | No hard enforcement; adjacency-only. |
| Interlaminar shear / disorientation (avoid 0/90 adjacency) | Yes (baseline + strict) | `sst/rules/interlaminar.py` (`InterlaminarShearRule`) | Hard + Soft | `tests/test_kernels.py`, `tests/test_solver.py`, `tests/test_rule_modes.py` | `variant=DELTA_45` forbids +45/-45 adjacency and can conflict with coupling preference; no weighted disorientation gradient beyond this. |
| Same-angle adjacency (spread identical orientations) | Yes (Soft only) | `sst/rules/same_angle_adjacency.py` (`SameAngleAdjacencyRule`) | Soft | `tests/test_solver.py`, `tests/test_rule_modes.py` | No hard enforcement. |
| Drop-off monotonicity across panels | Yes | `sst/model/constraints.py` (`active[r][p] >= active[r][p+1]`) | Hard | `tests/test_drop_masks.py`, `tests/test_kernels.py` | None. |
| Drop-off uniform distribution (avoid drop packages) | Yes (Soft only) | `sst/rules/dropoff_uniform.py` (`DropOffUniformRule`) | Soft | `tests/test_drop_masks.py`, `tests/test_rule_modes.py` | No hard spacing enforcement. |
| Drop-off symmetry (mirror drops) | Partial | `sst/rules/symmetry.py` + half-laminate | Hard if symmetry enabled | `tests/test_drop_masks.py` | Requires symmetry rule to be enabled; otherwise not enforced. |
| Drop-off balance (paired drops +45/-45) | Partial | `sst/rules/balance.py` (counts only) | Hard if balance enabled | `tests/test_integration_solver.py` | No explicit drop-pair symmetry beyond balanced counts per panel. |
| User fixed cells (angles or DROP) | Yes | `sst/model/constraints.py` (locks) | Hard | `tests/test_acceptance.py`, `tests/test_drop_locks.py`, `tests/test_kernels.py` | None. |
| User target counts per panel | Yes | `sst/model/constraints.py` (targets) | Hard (EXACT Basic Mode) | `tests/test_acceptance.py`, `tests/test_input_validator.py` | Target value 0 is a hard zero; sparse/unconstrained counts are not supported in Basic Mode. |
| DROP as presence/absence (not an angle) | Yes | `sst/model/variables.py` (`active`/`drop`) | Hard | `tests/test_drop_masks.py`, `tests/test_drop_locks.py` | None. |
| Thin panel non-contiguous locks | Yes | Counts-only thickness in `sst/model/constraints.py` | Hard | `tests/test_acceptance.py` | None. |
| Monotonicity with DROP locks (cross-panel) | Yes | `sst/model/constraints.py` + `sst/solve/validation.py` | Hard | `tests/test_input_validator.py`, `tests/test_drop_locks.py` | None. |
| Deterministic reproducibility (single worker) | Yes | `sst/solve/problem.py` (`random_seed`, `num_search_workers`) | Hard (test discipline) | `tests/test_integration_solver.py`, `tests/conftest.py` | Multi-worker runs may be nondeterministic; metrics-only stability in tests/quality gate. |
| Early infeasibility validation | Yes | `sst/solve/validation.py` (`InputValidator`) | Pre-check | `tests/test_input_validator.py` | Includes panel ordering, exact-count checks, and cross-panel odd mid-plane consistency. |
| Quality gate (pass rate + performance + determinism) | Yes | `tools/quality_gate.py` | Runner | — | Expand metrics as Boeing rules evolve. |
| Repair functions (contiguity / damtol) | No | — | — | `tests/test_gaps.py` | CP-SAT formulation has no explicit repair pipeline. |
| Drop mask generator (staggered) | No | — | — | `tests/test_gaps.py` | No `generate_staggered_drop_mask` in current codebase. |
| First two plies +/-45 on both surfaces | Partial | `sst/rules/external_plies.py` (`ExternalPliesRule`) | Hard + Soft | `tests/test_rule_modes.py`, `tests/test_gaps.py` | Supported via `n_surface_plies=2` + `both_surfaces=true`; not the default. |
| General disorientation gradient (beyond 0/90) | Partial | `sst/rules/interlaminar.py` (`InterlaminarShearRule`) | Hard + Soft | `tests/test_rule_modes.py`, `tests/test_gaps.py` | Strict `DELTA_45` variant implemented; no graded penalties beyond strict adjacency bans. |
