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
- `materials` (optional, object): lamina cards + override assignments for post-process ABD calculation.
- `locks` (optional, list): pre-solve hard cell locks (row/panel/value).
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

### Materials

Optional material configuration for ABD post-processing:

```json
{
  "materials": {
    "units": { "modulus": "GPa", "length": "mm" },
    "cards": [
      {
        "id": "DEFAULT",
        "name": "Default UD",
        "E1": 135.0,
        "E2": 10.0,
        "G12": 5.0,
        "nu12": 0.3,
        "ply_thickness": 0.125
      }
    ],
    "global_card_id": "DEFAULT",
    "panel_overrides": [{ "panel_name": "P2", "card_id": "MAT_B" }],
    "ply_overrides": [{ "panel_name": "P3", "ply_number": 2, "card_id": "MAT_C" }]
  }
}
```

Notes:

- `materials` is ignored by the solver objective/constraints; it is carried through for ABD post-processing.
- Override precedence is `ply > panel > global`.
- `ply_number` is 1-based and refers to the active plies in top-to-bottom order for the resolved panel stack.
- Supported units:
  - `modulus`: `Pa`, `MPa`, `GPa`
  - `length`: `m`, `mm`
- Validation errors in `materials` do not make solve infeasible, but they disable the UI-side `Calculate ABD` action until corrected.

### Locks

Optional pre-solve hard locks:

```json
{
  "locks": [
    { "row": 3, "panel": 4, "value": "90" },
    { "row": 3, "panel": 5, "value": "DROP" }
  ]
}
```

Rules:

- `row` and `panel` are 0-based integers.
- `value` is case-insensitive and must be one of: `0`, `90`, `+45`, `-45`, `DROP`.
- Duplicate locks on the same `(row, panel)` are deduplicated when values match.
- Conflicting duplicate locks on the same `(row, panel)` return `INVALID_INPUT`.
- Out-of-bounds lock indices return `INVALID_INPUT`.

### Rules

Rules are configured as:

```json
{ "name": "Symmetry", "enabled": true, "mode": "HARD", "weight": 1, "params": {} }
```

Supported rule names correspond to the existing rule classes (e.g., `Symmetry`, `Balance`, `MaxGrouping`, `ExternalPlies`, `NoSurfaceDrop`, `NoNearMidplaneDrop`, `GeneralDisorientation`, `InterlaminarShear`, `RegularDistribution`, `DropOffUniform`, `DropOffPackage`, `DropOffSymmetry`, `DropOffPairing`, `SameAngleAdjacency`, `Coupling`, `BucklingPlacement`, `LateralBending`, `OrientationPercentage`).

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
- `NoNearMidplaneDrop` (drop-only core rule):
  - `n_core` (default `1`): number of rows closest to the symmetry line protected from DROP
  - `profile` (`"linear"` default or `"flat"`)
  - Example: `R_full=6`, `n_core=2` protects full rows `{1,2,3,4}`.
- `LateralBending` (surface placement preference):
  - `surface_angles` (list of angle strings; default `["90"]`): angles to prefer near surfaces (penalized away from surfaces).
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
      "surface_guard_rows": 2,
      "valley_count_weight": 1,
      "valley_depth_weight": 1,
      "strict_strategy_id": false
    }
  }
}
```

Strategy options:

- `FAST`: anti-packaging + surface guard (lightweight).
- `SAWTOOTH`: anti-packaging + surface guard + valley sawtooth objective (encourages a zig-zag drop-front with more local minima across boundaries).
- `SAWTOOTH_ANGLE`: `SAWTOOTH` + per-angle valley shaping.
- `PLY_DROP_ALTERNATION`: prioritizes alternating same-angle drops across consecutive boundaries, then anti-packaging, then surface guard.
- `SAME_ANGLE_ORDER_BREAK`: prioritizes breaking monotonic row ordering within the same angle over a configurable row window, then same-angle alternation, anti-packaging, and surface guard.

Strategy id normalization is case-insensitive; spaces and hyphens are normalized to underscores.
Allowed ids are `FAST`, `SAWTOOTH`, `SAWTOOTH_ANGLE`, `PLY_DROP_ALTERNATION`, and `SAME_ANGLE_ORDER_BREAK`.
Legacy ids (`BALANCED`, `BEST`, `MULTI_PANEL`, `SURFACE_GUARD`, `DROP_AREA_BALANCE`, `SYMMETRIC_UNIFORM`, and known aliases)
are mapped to `SAWTOOTH` with a note.
Legacy `SAWTOOTH_CROSS` inputs are accepted as a deprecated alias for `PLY_DROP_ALTERNATION`.

Parameter bounds (clamped if out of range):

- `surface_guard_rows`: 0..R/4 (R = max thickness)
- `valley_count_weight`: 0..1_000_000 (SAWTOOTH only; multiplied by `drop_off.weight`)
- `valley_depth_weight`: 0..1_000_000 (SAWTOOTH only; multiplied by `drop_off.weight`)
- `angle_valley_count_weight`: 0..1_000_000 (SAWTOOTH_ANGLE only)
- `angle_valley_depth_weight`: 0..1_000_000 (SAWTOOTH_ANGLE only)
- `cross_boundary_weight`: 0..1_000_000 (`PLY_DROP_ALTERNATION` and `SAME_ANGLE_ORDER_BREAK`)
- `same_angle_order_window`: 3..1_000_000 (`SAME_ANGLE_ORDER_BREAK` only; default `3`)
- `strict_strategy_id`: bool (API-only; when true, unknown strategy ids return INVALID_INPUT)

Drop quality metrics are reported under `metrics.drop_quality` and include adjacent pairs, surface drops,
and sawtooth signals (`valley_count`, `valley_depth_total`). Alternation-oriented results also expose
`alternation_conflicts` while preserving the legacy raw metric `cross_boundary_same_angle`.
Order-break-oriented results also expose `same_angle_order_conflicts`.
Notes and warnings can be emitted for unknown strategy ids, deprecated id mapping, and coefficient scaling/caps.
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
      "panel_names": ["P1", "P2"],
      "materials": {
        "units": {"modulus": "GPa", "length": "mm"},
        "cards": [{"id": "DEFAULT", "name": "Default UD", "E1": 135.0, "E2": 10.0, "G12": 5.0, "nu12": 0.3, "ply_thickness": 0.125}],
        "global_card_id": "DEFAULT",
        "panel_overrides": [],
        "ply_overrides": []
      },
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
        "drop_valley_count": 0,
        "drop_valley_depth_total": 0,
        "drop_quality": {
          "strategy_id": "FAST",
          "totals": {
            "total_drops": 0,
            "adjacent_drop_pairs": 0,
            "max_consecutive": 0,
            "surface_drop_count": 0,
            "valley_count": 0,
            "valley_depth_total": 0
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
    "materials": {
      "units": {"modulus": "GPa", "length": "mm"},
      "cards": [{"id": "DEFAULT", "name": "Default UD", "E1": 135.0, "E2": 10.0, "G12": 5.0, "nu12": 0.3, "ply_thickness": 0.125}],
      "global_card_id": "DEFAULT",
      "panel_overrides": [],
      "ply_overrides": []
    },
    "drop_off": {
      "enabled": true,
      "strategy_id": "FAST",
      "strategy_id_raw": "FAST",
      "weight": 10,
      "params": {
        "surface_guard_rows": 2,
        "valley_count_weight": 1,
        "valley_depth_weight": 1,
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

`rule_report.DropOffStrategy` includes `strategy_id_raw`, `strategy_id_normalized`, `base_weight_raw`,
`base_weight_effective`, term counts (`package_terms`, `surface_terms`, `sawtooth_terms`), and any rule notes.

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
