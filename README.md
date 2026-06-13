# CompositeOptimizer

## How To Run Quality Gate Locally
- Python: `3.14.3`
- Install dependencies: `python -m pip install -r requirements.txt`
- `pytest -q` includes gap tests that are expected to fail until Boeing gaps are implemented.
- Baseline (exclude gaps, fast): `python -m pytest -q -m "not gap and not slow"`
- Full run (includes gaps): `python -m pytest -q`
- Baseline selector: `python -m pytest -q -m "not gap"`
- Slow tests only: `python -m pytest -q -m slow`
- Quality gate baseline: `python -m tools.quality_gate --skip-gap --profile baseline`
- Quality gate full (nightly): `python -m tools.quality_gate --include-slow --skip-gap --profile full`
- Quality gate extreme (weekly/manual): `python -m tools.quality_gate --include-slow --skip-gap --profile extreme`
- Quality gate full with gaps (weekly/manual): `python -m tools.quality_gate --include-slow --include-gap --profile full`
  - Optional guardrail: `--max-benchmark-seconds <N>` caps time per benchmark.
- `artifacts/quality_gate/quality_gate_summary.json` is a runtime artifact; do not commit. CI uploads it as an artifact.
- `artifacts/basic_mode_images` are golden; update them only via deterministic regeneration.

## Solve Modes (Engine)
Basic Mode requires exact counts per panel (targets must sum to T for every panel).

Deprecated (UI): `single_best`, `timed`, and `n_best` are still supported by the engine/API, but the Desktop UI now encourages streaming modes (`LIVE` / `TEST`) for interactive workflows.

```python
from sst.model import RuleConfig
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule
from sst.solve import SSTProblem, StopToken, solve_n_best, solve_single_best, solve_timed

targets = [{"0": 1, "90": 1, "+45": 1, "-45": 1}]
rules = [SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))]
problem = SSTProblem(T=[4], targets=targets, rules=rules, num_search_workers=4, random_seed=7)

single = solve_single_best(problem, time_limit_s=5.0, slice_time_s=1.0)
timed = solve_timed(
    problem,
    total_time_budget_s=60.0,
    per_attempt_cut_time_s=10.0,
    slice_time_s=1.0,
    store_non_improving=True,
)
nbest = solve_n_best(
    problem,
    n_best=5,
    per_attempt_cut_time_s=5.0,
    total_time_budget_s=120.0,
    slice_time_s=1.0,
    store_non_improving=True,
)
```

Compatibility modules `sst_cp_sat.py` and `sst_scoring.py` remain available for
legacy scripts, tests, and older documentation. New code should import directly
from `sst.model`, `sst.rules`, `sst.solve`, and `sst.scoring`.

## Basic Mode API (UI-Ready)
For the stable Basic Mode API entrypoint, schema, and examples, see:

- `docs/basic_mode_api.md`

## RegularDistribution Rule
Details on the RegularDistribution rule (legacy vs strided, parameters, tests, and benchmarking) are in:

- `docs/regular_distribution.md`

## Determinism Notes
- For Boeing QA runs, prefer `num_search_workers=1` with a fixed seed for reproducible stacks.
- Multi-worker runs may return different but still valid solutions; use the quality gate determinism summary to confirm metrics stability.

## Basic Mode Image Generation (No UI)
Generate SST images for the two Basic Mode tables and JSON summaries:

```
python -m tools.generate_basic_mode_images --out artifacts/basic_mode_images --time-per-table 60 --workers 8 --seed 1
```

Outputs (in the `--out` directory):
- `table1.png`, `table2.png`
- `table1.json`, `table2.json`

Key options:
- `--time-per-table <seconds>`: solve budget per table
- `--workers <int>`: CP-SAT worker count
- `--seed <int>`: base seed
- `--mode {timed,single}`: solve mode
- `--n-best <int>`: render multiple solutions per table
- `--deterministic`: force single-worker + fixed seed for repeatable outputs

Image legend:
- `+45`: yellow
- `-45`: green
- `90`: light blue
- `0`: red
- `DROP`: blank/white
- Symmetry line marks the laminate mid-plane when enabled.

## Desktop UI (PySide6)

### Run the UI (Development)

```bash
python -m sst.ui_main
```

Requirements:
- Dependencies from `requirements.txt` (includes PySide6)

### UI Features

The Desktop UI provides a comprehensive interface for composite laminate optimization:

**Left Sidebar:**
- **Rule Set Panel**: Configure optimization rules (Symmetry, Balance, Disorientation, etc.)
  - Preset configurations (Default TUSAŞ, Minimal, Strict)
  - Enable/disable rules, set Hard/Soft mode, adjust weights
  - Configure rule-specific parameters
  - Drop-Off Strategy dropdown (soft-only) with FAST/SAWTOOTH options
  - SAWTOOTH weights (Valley Count / Valley Depth) shown only when SAWTOOTH is selected
- **Basic Mode Panel**: Define panel specifications
  - Set number of panels
  - Configure ply counts per angle (0°, 90°, +45°, -45°)
  - Configure Paint Grid (pre-solve hard locks)
    - Tools: `+45`, `-45`, `0`, `90`, `DROP`, `NULL`
    - Angle paint auto-fills the same row to the left (prefix)
    - `DROP` paint auto-fills the same row to the right (suffix)
    - `NULL` erases explicit paint
  - Live validation for panel order, symmetry parity, and balance
- **Solve Mode Panel**: Choose solving strategy
  - LIVE (Improve + Next): Stream improving incumbents until Next
  - TEST (Stream Feasible): Objective OFF; stream feasibles until Stop (forces workers=1)
  - (Deprecated) Single Best / Timed / N-Best: discouraged in UI; use LIVE/TEST
  - Engine settings (workers, seed, deterministic mode)

**Right Panel:**
- **Preview**: Large solution visualization with zoom controls
- **Thumbnails**: Quick access to all found solutions
- **Details**: Solution metadata, metrics, and rule compliance
- **Export**: Save results as JSON or PNG, open artifacts folder

**Bottom Panel:**
- **Log/Messages**: Real-time solve progress and status updates

### How IPC Works

The UI communicates with the solver via a subprocess using JSON-lines protocol over stdin/stdout.

**Message Types:**

1. **UI → Worker:**
   ```json
   {"type": "JOB", "job_id": "abc123", "payload": {...}}
   {"type": "STOP", "job_id": "abc123"}
   ```

2. **Worker → UI:**
   ```json
   {"type": "ACK", "job_id": "abc123"}
   {"type": "PROGRESS", "job_id": "abc123", "payload": {"stage": "solving", "msg": "...", "elapsed_s": 1.5}}
   {"type": "SOLUTION", "job_id": "abc123", "rank": 1, "payload": {"summary": {...}, "grid": [...]}}
   {"type": "IDLE", "job_id": "abc123", "payload": {"status": "OPTIMAL", "solution_count": 12, "elapsed_s": 3.2}}
   {"type": "DONE", "job_id": "abc123", "payload": {"status": "OK", "solution_count": 3}}
   {"type": "ERROR", "job_id": "abc123", "error_code": "...", "message": "..."}
   ```

### Artifact Output Locations

When a solve completes, artifacts are written to:

```

### Pre-Solve Locks (Paint Grid)

The UI can now send cell-level hard locks before solve:

```json
"locks": [
  { "row": 3, "panel": 4, "value": "90" },
  { "row": 3, "panel": 5, "value": "DROP" }
]
```

- `row`/`panel` are 0-based.
- Allowed values: `0`, `90`, `+45`, `-45`, `DROP` (case-insensitive).
- If omitted, solver behavior is unchanged.
artifacts/ui_runs/<timestamp>_<job_id>/
├── request.json          # The solve request
├── solution.json         # Full response with all solutions
├── solution_1.png        # First solution image
├── solution_2.png        # Second solution image (if multiple)
└── ...
```

### Internationalization (i18n)

The UI uses Qt's translation mechanism and ships with:
- `en_US`
- `tr_TR`

Translation files are in `i18n/`:
- `sst_en_US.ts`
- `sst_tr_TR.ts`

To add a new language:
1. Add a new `sst_<locale>.ts` file in `i18n/`
2. Refresh sources with `pyside6-lupdate`
3. Translate the new `.ts` file in Qt Linguist or your preferred workflow
4. Compile `.qm` files with `pyside6-lrelease`
5. Run `python -m tools.i18n_audit` before shipping

Display-layer localization applies to UI text, dialogs, validation/help content, and report/export captions. Machine-facing JSON/request/session keys remain English and stable by design.

## Drop-Off Strategies (Basic Mode)

Drop-off is always soft: it never makes the model infeasible. The solver only adds objective penalties.

Default behavior (if not specified) is `FAST`.

**Strategies:**
- `FAST`: anti-packaging + surface guard.
- `SAWTOOTH`: anti-packaging + surface guard + valley sawtooth objective (encourages a zig-zag drop-front with more local minima across boundaries).
- `SAWTOOTH_ANGLE`: `SAWTOOTH` + per-angle valley shaping.
- `PLY_DROP_ALTERNATION`: prioritizes alternating same-angle drops across consecutive boundaries, then anti-packaging, then surface guard.
- `SAME_ANGLE_ORDER_BREAK`: prioritizes breaking monotonic row ordering within the same angle over a configurable row window, then same-angle alternation, anti-packaging, and surface guard.

**Strategy id normalization / aliases:**
- Case-insensitive; spaces and hyphens normalized to underscores.
- Allowed ids: `FAST`, `SAWTOOTH`, `SAWTOOTH_ANGLE`, `PLY_DROP_ALTERNATION`, `SAME_ANGLE_ORDER_BREAK`.
- Legacy ids (`BALANCED`, `BEST`, `MULTI_PANEL`, `SURFACE_GUARD`, `DROP_AREA_BALANCE`, `SYMMETRIC_UNIFORM`, and known aliases) map to `SAWTOOTH` with a note.
- Legacy `SAWTOOTH_CROSS` maps to `PLY_DROP_ALTERNATION` with a note.

**Key params (clamped):**
- `surface_guard_rows`: 0..R/4 (R = max thickness). UI uses the default.
- `valley_count_weight`: int >= 0 (SAWTOOTH only; UI control)
- `valley_depth_weight`: int >= 0 (SAWTOOTH only; UI control)
- `angle_valley_count_weight`: int >= 0 (SAWTOOTH_ANGLE only; UI control)
- `angle_valley_depth_weight`: int >= 0 (SAWTOOTH_ANGLE only; UI control)
- `cross_boundary_weight`: int >= 0 (`PLY_DROP_ALTERNATION` and `SAME_ANGLE_ORDER_BREAK`; UI control)
- `same_angle_order_window`: int >= 3 (`SAME_ANGLE_ORDER_BREAK` only; UI control, default `3`)
- `strict_strategy_id`: bool (API-only; when true, unknown strategy ids return INVALID_INPUT)

**Drop quality metrics (compare strategies):**
- `adjacent_drop_pairs`, `max_consecutive`, `surface_drop_count`
- `valley_count`, `valley_depth_total`

**Notes & warnings:**
- Unknown strategy ids emit warnings (or errors in strict mode).
- Deprecated strategy ids are mapped to `SAWTOOTH` with a note.
- When both top-level and legacy `params.strategy_id` are present and differ, a note explains the override.
- Weight scaling/cap notes appear when coefficients are reduced to stay within safe objective limits.
- Outputs include `strategy_id_raw` alongside normalized strategy id for traceability.
- Drop-off scoped notes/warnings are returned in `solver.drop_off`.
