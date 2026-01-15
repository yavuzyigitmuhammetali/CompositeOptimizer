# Test Matrix (Current State Assessment)

This matrix maps Boeing requirements and user constraints to the current CP-SAT implementation,
indicating whether each rule is implemented, how it is enforced, and where tests cover it.

| Rule / Requirement | Implemented? | Mechanism (code) | Hard / Soft | Test Coverage | Known Gaps / Notes |
| --- | --- | --- | --- | --- | --- |
| Rule 1 Symmetry | Yes | `sst/rules/symmetry.py` (`SymmetryRule`) + half-laminate in `sst/solve/problem.py` | Hard + Soft | `tests/test_integration_solver.py`, `tests/test_kernels.py`, `tests/test_drop_masks.py` | Soft weighting is distance-based only; no explicit “near neutral axis” guidance beyond penalty weighting. |
| Rule 2 Balance (+45/-45) | Yes | `sst/rules/balance.py` (`BalanceRule`) | Hard + Soft | `tests/test_integration_solver.py`, `tests/test_kernels.py` | Only balances +45/-45 counts; no soft placement of unbalanced plies near mid-plane. |
| Rule 3 Orientation percentages | Yes | `sst/rules/orientation_percentage.py` (`OrientationPercentageRule`) | Hard + Soft | `tests/test_orientation_percentage_rule.py`, `tests/test_input_validator.py` | No default Boeing ratios wired in; min/max must be configured per run. |
| Rule 4 External plies | Partial | `sst/rules/external_plies.py` (`ExternalPliesRule`) | Hard + Soft | `tests/test_integration_solver.py` | Hard enforces top surface ply is +/-45 only; does not enforce first two plies or both surfaces. |
| Rule 5 Regular distribution | Yes (Soft) | `sst/rules/regular_distribution.py` (`RegularDistributionRule`) | Soft | `tests/test_solver.py` | No hard enforcement; penalty only. |
| Rule 6 Maximum grouping | Yes | `sst/rules/max_grouping.py` (`MaxGroupingRule`) | Hard | `tests/test_infeasibility.py`, `tests/test_integration_solver.py` | Thickness-dependent max group not modeled; parameter must be set externally. |
| Rule 7 Buckling behavior (45 away from mid-plane) | No | — | — | None (gap) | No rule or objective for this guidance. |
| Rule 8 Lateral bending stiffness (90 away from mid-plane) | No | — | — | None (gap) | No rule or objective for this guidance. |
| Minimize coupling (45/-45 adjacent) | Yes (Soft) | `sst/rules/coupling.py` (`CouplingRule`) | Soft | `tests/test_solver.py` | Only adjacency preference; no hard enforcement. |
| Minimize interlaminar shear (avoid 0/90 adjacency) | Partial | `sst/rules/interlaminar.py` (`InterlaminarShearRule`) | Hard + Soft | `tests/test_solver.py`, `tests/test_kernels.py` | Only blocks 0/90 adjacency; no general disorientation gradient. |
| Drop-off monotonicity across panels | Yes | `sst/model/constraints.py` (`active[r][p] >= active[r][p+1]`) | Hard | `tests/test_drop_masks.py` | None. |
| Drop-off uniform distribution | Yes (Soft) | `sst/rules/dropoff_uniform.py` (`DropOffUniformRule`) | Soft | `tests/test_drop_masks.py`, `tests/test_scoring.py` | Soft penalty only; no hard spacing enforcement. |
| Drop-off symmetry (mirror drops) | Partial | `sst/rules/symmetry.py` + half-laminate | Hard if symmetry enabled | `tests/test_drop_masks.py` | Requires symmetry rule to be enabled; otherwise not enforced. |
| Drop-off balance (drop +45 vs -45 pairs) | Partial | `sst/rules/balance.py` (counts only) | Hard if balance enabled | `tests/test_integration_solver.py` | No explicit drop-pair symmetry beyond balanced counts per panel. |
| User fixed cells (angles or DROP) | Yes | `sst/model/constraints.py` (locks) | Hard | `tests/test_acceptance.py`, `tests/test_drop_masks.py` | None. |
| User target counts per panel | Yes | `sst/model/constraints.py` (targets) | Hard when target > 0 | `tests/test_acceptance.py`, `tests/test_integration_solver.py` | Target value 0 means unconstrained by design. |
| DROP as presence/absence (not an angle) | Yes | `sst/model/variables.py` (`active`/`drop`) | Hard | `tests/test_drop_masks.py`, `tests/test_solver.py` | None. |
| Deterministic reproducibility | Yes | `SSTProblem(random_seed, num_search_workers=1)` | Hard (test discipline) | `tests/test_integration_solver.py`, `tests/conftest.py` | Multi-worker runs may be nondeterministic. |
| Early infeasibility validation | Partial | `sst/solve/validation.py` (`InputValidator`) | Pre-check | `tests/test_input_validator.py` | Only catches obvious conflicts; does not cover all rule combinations. |
| Repair functions (contiguity / damtol) | No | — | — | `tests/test_gaps.py` | CP-SAT formulation has no explicit repair pipeline. |
| Drop mask generator (staggered) | No | — | — | `tests/test_gaps.py` | No `generate_staggered_drop_mask` in current codebase. |
