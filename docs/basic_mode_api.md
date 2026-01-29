# Basic Mode API (UI-Ready)

This API provides a stable entrypoint for Basic Mode. It validates a JSON-like input spec, runs the CP-SAT solver with a selected solve mode, and returns structured results for UI integration.

## Entrypoint

```python
from sst.api.basic_mode_service import solve_basic_mode

response = solve_basic_mode(request_dict)
payload = response.to_dict()
```

## Request Schema

Top-level fields:

- `panels` (required, list): ordered thickest -> thinnest.
- `rules` (optional, list): rule configs.
- `drop_off` (optional, object): drop-off strategy profile (soft-only).
- `solve` (required, object): solve mode config.
- `artifacts` (optional, object): image/json artifact output.

### Panels

Each panel must include exact counts:

```json
{
  "name": "P1",
  "count0": 6,
  "count90": 6,
  "count45": 4,
  "countm45": 4
}
```

Semantics:

- Counts are exact (Basic Mode only).
- `0` means forbidden (no plies of that angle are allowed).
- Thickness is derived: `T[p] = count0 + count90 + count45 + countm45`.
- Panels must be listed in non-increasing thickness order (no silent reordering).
- `DROP` is not an input value in Basic Mode; ply drops arise only from panel thickness differences.
- Cell-level locks and explicit DROP targets are Advanced Mode only.

### Rules

Rules are configured as:

```json
{ "name": "Symmetry", "enabled": true, "mode": "HARD", "weight": 1, "params": {} }
```

Supported rule names correspond to the existing rule classes (e.g., `Symmetry`, `Balance`, `MaxGrouping`, `ExternalPlies`, `NoSurfaceDrop`, `GeneralDisorientation`, `InterlaminarShear`, `RegularDistribution`, `DropOffUniform`, `DropOffPackage`, `DropOffSymmetry`, `DropOffPairing`, `SameAngleAdjacency`, `Coupling`, `BucklingPlacement`, `LateralBending`, `OrientationPercentage`).

Key rule params used in Basic Mode:

- `GeneralDisorientation`:
  - `max_delta_deg` (default `45`)
  - `allow_same_angle` (default `true`)
  - `allowed_pairs` / `allow_matrix` (optional overrides for future use)
- `ExternalPlies` (first two external plies):
  - `n_surface_plies` (must be `2`)
  - `both_surfaces` (default `false`)
  - `allowed_orders` (list, one or both of `["+45/-45", "-45/+45"]`; default allows both)
  - Legacy params `require_no_drop`, `allowed_surface_angles`, `forbid_surface_0_90` are deprecated and ignored; use `NoSurfaceDrop` for drop control.
- `NoSurfaceDrop` (drop-only surface rule):
  - `n_surface` (default `1`)
  - `profile` (`"linear"` default or `"flat"`)
- `OrientationPercentage` (ply orientation ratios):
  - `min_pct` (default `0.08`)
  - `max_pct` (default `0.67`)
  - `allow_special_max80` (default `false`), when true and `max_pct` is omitted, uses `0.80` as the upper bound.
  - Basic Mode validation uses grouped ratios: `0`, `+/-45` (sum of +45 and -45), `90`.

Warnings are returned when a rule is configured `SOFT` but is enforced `HARD` (e.g., `MaxGrouping`).

### Drop-Off Strategy (Soft-Only)

Drop-off is always soft in Basic Mode and never adds infeasible constraints. The solver only applies objective penalties.

If `drop_off` is omitted, it defaults to `FAST` with safe parameters.

Schema:

```json
{
  "drop_off": {
    "enabled": true,
    "strategy_id": "FAST",
    "weight": 10,
    "params": {
      "bin_count": 4,
      "cover_count": 2,
      "stagger_delta": 1,
      "anti_package_weight": 1,
      "binned_weight": 1,
      "cumulative_weight": 1,
      "surface_weight": 1,
      "stagger_weight": 1,
      "balance_weight": 1,
      "midplane_weight": 1,
      "lexicographic": false,
      "strict_strategy_id": false
    }
  }
}
```

Strategy options:

- `FAST`: anti-packaging + surface guard (fastest).
- `BALANCED`: binned uniformity + anti-packaging + surface guard.
- `BEST`: cumulative uniformity + anti-packaging + midplane symmetry + surface guard.
- `MULTI_PANEL`: cumulative uniformity + anti-packaging + cross-boundary stagger + surface guard.
- `SURFACE_GUARD`: surface-only protection for outer plies.
- `DROP_AREA_BALANCE`: adds soft +/-45 drop balance in the drop-off area.
- `SYMMETRIC_UNIFORM`: cumulative uniformity + midplane symmetry + surface guard.

Strategy id normalization is case-insensitive; spaces and hyphens are normalized to underscores. Common aliases like
`BEST_PROFILE`, `MULTI-PANEL`, `SURFACE-GUARD`, and `DROP_AREA` are accepted unless `strict_strategy_id` is true.

Component intent mapping:
- `LOCAL_ANTI_PACKAGE`: discourage adjacent drop packaging.
- `BINNED_UNIFORMITY` / `CUMULATIVE_DEVIATION`: encourage uniform through-thickness distribution.
- `MIDPLANE_SYMMETRIC`: prefer symmetric drop distribution about the mid-plane.
- `SURFACE_GUARD`: protect outer plies from drops.
- `CROSS_BOUNDARY_STAGGER`: avoid aligned drop lines across panel boundaries.
- `DROP_AREA_BALANCE`: soft +45/-45 balance in the drop-off area.

Parameter bounds (clamped if out of range):

- `bin_count`: 2..8
- `cover_count`: 0..R/4 (R = max thickness)
- `stagger_delta`: 0..2
- `lexicographic`: bool (when true, surface/midplane symmetry dominate lower tiers)
- `anti_package_weight`, `binned_weight`, `cumulative_weight`, `surface_weight`, `stagger_weight`, `balance_weight`, `midplane_weight`: 0..1000
- `strict_strategy_id`: bool (when true, unknown strategy ids return INVALID_INPUT)

Drop quality metrics are reported under `metrics.drop_quality` and include adjacent pairs, surface drops,
midplane symmetry violations, uniformity deviations, and cross-boundary overlap for quick comparisons.
Notes and warnings can be emitted for unknown strategy ids, coefficient scaling/caps, lexicographic fallback,
and components effectively disabled by scaling.
The `solver.drop_off` payload includes `notes` and `warnings` (drop-off scoped), and each solution includes
`notes` with per-rule messages (including DropOffStrategy).

### Solve Modes

`solve.mode` must be one of:

- `single_best`
- `timed`
- `n_best`

Common options:

- `deterministic` (bool): forces single-worker + fixed seed.
- `num_search_workers` (int): solver workers.
- `random_seed` (int): base seed.
- `slice_time_s` (float): slice time used by the engine (default 1.0).

Mode-specific options:

`single_best`:
- `time_limit_s` (float, optional)

`timed`:
- `total_time_budget_s` (float, required)
- `per_attempt_cut_time_s` (float, optional)

`n_best`:
- `n_best` (int, required)
- `total_time_budget_s` (float, optional)
- `per_attempt_cut_time_s` (float, optional)
- `max_attempts` (int, optional)
- `stall_patience` (int, optional)

### Artifacts (Optional)

```json
{
  "render": true,
  "output_dir": "artifacts/basic_mode_images",
  "base_name": "basic_mode",
  "include_all_solutions": false,
  "include_json": true,
  "symmetry_line": true,
  "title": "Preview"
}
```

When `render` is enabled, SST images are generated using the existing visualization helpers and referenced in the response.

## Output Schema

```json
{
  "status": "OK",
  "api_version": "basic_mode_api_v1",
  "errors": [],
  "warnings": [],
  "solutions": [
    {
      "status": "OPTIMAL",
      "objective_value": 120,
      "grid": [["0", "+45"], ["90", "DROP"]],
      "rule_report": {"Balance": {"penalty": 0, "count": 0}},
      "notes": {},
      "stats": {},
      "metrics": {
        "panel_counts": [{"0": 1, "90": 0, "+45": 1, "-45": 0}],
        "drop_monotonic": true,
        "symmetric": true,
        "balanced": true,
        "max_contiguity": 2,
        "drop_adjacent_pairs": 0,
        "drop_max_consecutive": 0,
        "drop_surface_count": 0,
        "drop_midplane_violations": 0,
        "drop_quality": {
          "strategy_id": "FAST",
          "totals": {
            "total_drops": 0,
            "adjacent_drop_pairs": 0,
            "max_consecutive": 0,
            "surface_drop_count": 0,
            "midplane_symmetry_violations": 0,
            "bin_deviation_sum": 0,
            "cumulative_deviation_sum": 0,
            "cross_boundary_overlap": 0
          }
        }
      },
      "attempt": 0,
      "seed": 1,
      "stage": "final",
      "time_s": 0.12
    }
  ],
  "solver": {
    "mode": "single_best",
    "status": "OPTIMAL",
    "elapsed_s": 0.22,
    "deterministic": true,
    "num_search_workers": 1,
    "random_seed": 1,
    "drop_off": {
      "enabled": true,
      "strategy_id": "FAST",
      "strategy_id_raw": "FAST",
      "weight": 10,
      "params": {
        "bin_count": 4,
        "cover_count": 2,
        "stagger_delta": 1,
        "anti_package_weight": 1,
        "binned_weight": 1,
        "cumulative_weight": 1,
        "surface_weight": 1,
        "stagger_weight": 1,
        "balance_weight": 1,
        "midplane_weight": 1,
        "lexicographic": false,
        "strict_strategy_id": false
      },
      "notes": [],
      "warnings": []
    },
    "attempts": []
  },
  "artifacts": {
    "rendered_images": ["artifacts/basic_mode_images/basic_mode.png"],
    "summary_json": "artifacts/basic_mode_images/basic_mode.json"
  }
}
```

`rule_report.DropOffStrategy` includes `strategy_id_raw`, `base_weight_raw`, `base_weight_effective`,
`components_active`, and per-component penalty breakdowns
(`components[component].penalty`, `components[component].count`, `components[component].terms`,
`components[component].effective_weight`).

### Error Codes

Common error codes returned by `errors`:

- `PANEL_LIST_MISSING`
- `PANEL_INVALID`
- `PANEL_COUNT_MISSING`
- `PANEL_COUNT_INVALID`
- `PANEL_COUNT_NEGATIVE`
- `PANEL_ORDER_INVALID`
- `SYMMETRY_ODD_T_WITH_EVEN_R`
- `SYMMETRY_PARITY_INVALID`
- `SYMMETRY_MIDPLANE_INCONSISTENT`
- `BALANCE_MISMATCH`
- `SURFACE_PLIES_INFEASIBLE`
- `RULE_NAME_MISSING`
- `RULE_NAME_UNKNOWN`
- `RULE_MODE_INVALID`
- `RULE_WEIGHT_INVALID`
- `RULE_PARAMS_INVALID`
- `SOLVE_CONFIG_MISSING`
- `SOLVE_MODE_INVALID`
- `SOLVE_PARAM_INVALID`
- `SOLVE_PARAM_MISSING`
- `COUNTS_SEMANTICS_UNSUPPORTED`
- `CONSTRAINT_INFEASIBLE`

Common warning codes:

- `RULE_SOFT_NOT_SUPPORTED`

Warning objects include machine-readable metadata:

- `rule_name`
- `requested_mode`
- `applied_mode`
- `reason`

## Example Request

```json
{
  "panels": [
    {"name": "P1", "count0": 1, "count90": 1, "count45": 1, "countm45": 1},
    {"name": "P2", "count0": 1, "count90": 1, "count45": 0, "countm45": 0}
  ],
  "rules": [
    {"name": "Symmetry", "mode": "HARD"},
    {"name": "Balance", "mode": "SOFT", "weight": 5}
  ],
  "solve": {
    "mode": "single_best",
    "time_limit_s": 0.5,
    "slice_time_s": 0.1,
    "deterministic": true,
    "num_search_workers": 1,
    "random_seed": 2
  }
}
```

## UI Integration Notes

- The response is JSON-serializable.
- `grid` is a list of rows (top to bottom) with values in `{"0","90","+45","-45","DROP"}`.
- Drop monotonicity and row-wise subset assumptions are enforced by the solver and reflected in the grid.
- Use `artifacts.render=true` for preview images without a UI.

## Reproduce Basic Mode Images

```
python tools/generate_basic_mode_images.py --out artifacts/basic_mode_images --time-per-table 60 --workers 8 --seed 1
```

## Tests / Quality Gate

```
python -m pytest -q -m "not gap and not slow"
python tools/quality_gate.py --skip-gap
```
