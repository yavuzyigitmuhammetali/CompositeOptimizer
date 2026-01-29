# CompositeOptimizer

## How To Run Quality Gate Locally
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

```python
from sst.solve import StopToken, solve_n_best, solve_single_best, solve_timed
from sst_cp_sat import RuleConfig, SSTProblem
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule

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
- PySide6: `pip install PySide6`
- All other dependencies from `requirements.txt`

### UI Features

The Desktop UI provides a comprehensive interface for composite laminate optimization:

**Left Sidebar:**
- **Rule Set Panel**: Configure optimization rules (Symmetry, Balance, Disorientation, etc.)
  - Preset configurations (Default TUSAŞ, Minimal, Strict)
  - Enable/disable rules, set Hard/Soft mode, adjust weights
  - Configure rule-specific parameters
  - Drop-Off Strategy dropdown (soft-only) with FAST/BALANCED/BEST/MULTI-PANEL/SURFACE-GUARD/DROP-AREA/SYMMETRIC-UNIFORM options
- **Basic Mode Panel**: Define panel specifications
  - Set number of panels
  - Configure ply counts per angle (0°, 90°, +45°, -45°)
  - Live validation for panel order, symmetry parity, and balance
- **Solve Mode Panel**: Choose solving strategy
  - Single Best: Find one optimal solution
  - Timed: Run multiple attempts within time budget
  - N-Best: Find top N unique solutions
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
   {"type": "DONE", "job_id": "abc123", "payload": {"status": "OK", "solution_count": 3}}
   {"type": "ERROR", "job_id": "abc123", "error_code": "...", "message": "..."}
   ```

### Artifact Output Locations

When a solve completes, artifacts are written to:

```
artifacts/ui_runs/<timestamp>_<job_id>/
├── request.json          # The solve request
├── solution.json         # Full response with all solutions
├── solution_1.png        # First solution image
├── solution_2.png        # Second solution image (if multiple)
└── ...
```

### Internationalization (i18n)

The UI uses Qt's translation mechanism. Translation files are in `i18n/`:
- `sst_en_US.ts` - English (US) template

To add a new language:
1. Copy `sst_en_US.ts` to `sst_<locale>.ts`
2. Translate strings using Qt Linguist
3. Compile with `lrelease` to generate `.qm` files

Currently shipping English-only.

## Drop-Off Strategies (Basic Mode)

Drop-off is always soft: it never makes the model infeasible. The solver only adds objective penalties.

Default behavior (if not specified) is `FAST`.

**Profiles:**
- `FAST`: anti-packaging + surface guard
- `BALANCED`: binned uniformity + anti-packaging + surface guard
- `BEST`: cumulative uniformity + anti-packaging + midplane symmetry + surface guard
- `MULTI_PANEL`: cumulative uniformity + anti-packaging + midplane symmetry + cross-boundary stagger + surface guard
- `SURFACE_GUARD`: surface-only protection for outer plies
- `DROP_AREA_BALANCE`: adds soft +/-45 drop balance in the drop-off area
- `SYMMETRIC_UNIFORM`: cumulative uniformity + midplane symmetry + surface guard

**Strategy id normalization / aliases:**
- Case-insensitive; spaces and hyphens normalized to underscores.
- Common aliases: `BEST_PROFILE`, `BEST-UNIFORM`, `MULTI-PANEL`, `SURFACE-GUARD`, `DROP_AREA`.

**Component intent mapping:**
- `LOCAL_ANTI_PACKAGE`: avoid grouped drop packages (adjacent drops).
- `BINNED_UNIFORMITY` / `CUMULATIVE_DEVIATION`: encourage uniform through-thickness distribution.
- `MIDPLANE_SYMMETRIC`: prefer symmetric drop distribution about the mid-plane.
- `SURFACE_GUARD`: protect outer plies from drops.
- `CROSS_BOUNDARY_STAGGER`: avoid aligned drop lines across panel boundaries.
- `DROP_AREA_BALANCE`: soft +45/-45 balance in the drop-off area.

**Key params (clamped):**
- `bin_count`: 2..8
- `cover_count`: 0..R/4 (R = max thickness)
- `stagger_delta`: 0..2
- `anti_package_weight`, `binned_weight`, `cumulative_weight`, `surface_weight`, `stagger_weight`, `balance_weight`, `midplane_weight`: 0..1000
- `lexicographic`: bool (when true, surface/midplane symmetry dominate lower tiers)
- `strict_strategy_id`: bool (when true, unknown strategy ids return INVALID_INPUT)

**Drop quality metrics (compare strategies):**
- `adjacent_drop_pairs`, `max_consecutive`, `surface_drop_count`, `midplane_symmetry_violations`
- `bin_deviation_sum`, `cumulative_deviation_sum`, `cross_boundary_overlap`

**Notes & warnings:**
- Unknown strategy ids emit warnings (or errors in strict mode).
- Weight scaling/cap notes appear when coefficients are reduced or lexicographic is skipped.
- Components that scale to zero are reported and effectively disabled for that solve.
- Outputs include `strategy_id_raw` alongside normalized strategy id for traceability.
- Drop-off scoped notes/warnings are returned in `solver.drop_off`.
