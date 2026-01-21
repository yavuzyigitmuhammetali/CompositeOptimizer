# RegularDistribution Rule

RegularDistribution is a **soft** objective that nudges same-oriented plies to be spread uniformly through the laminate. It combines a **global proportionality** signal (prefix discrepancy) with an optional **local anti-cluster** penalty (sliding windows). The optimized implementation keeps the same intent while reducing model size.

## Implementation Modes

- `impl="strided"` (default): evaluates prefix proportionality at **checkpoints** instead of every row, and samples cluster windows with a stride.
- `impl="legacy"`: identical to the original full-row implementation.

## Configuration Parameters

All parameters live under `RuleConfig(params={...})` for `RegularDistribution`.

- `impl`: `"strided"` (default) or `"legacy"`.
- `stride`: positive int. Checkpoints every `stride` full rows. If not set, auto-stride applies.
- `use_l2`: bool, default `False`. If `True`, uses squared deviation at checkpoints.
- `cluster_window`: int, default `3`. Window length for local clustering penalty.
- `cluster_k`: int, default `2`. Allowed plies per window before penalty.
- `cluster_weight`: int, default `1`. Multiplier on cluster penalty weight.
- `cluster_stride`: int, default = `stride`. Window start step for cluster sampling.
- `enable_cluster`: bool, default `True`.
- `scale_by_stride`: bool, default `True`. Multiplies prefix penalty weight by `stride`.
- `scale_by_cluster_stride`: bool, default `True`. Multiplies cluster penalty weight by `cluster_stride`.
- `scale_mode`: `\"linear\"` (default) or `\"none\"`. `none` disables both scalings.
- `disable_zero_skip`: bool, default `False`. If `False`, angles with target count `0` are skipped.

Cluster penalties are skipped when `cluster_window <= 1`, `cluster_window > R_full`, or `cluster_k >= cluster_window`.

### Auto stride heuristic

When `stride` is not provided:
- `R_full <= 24` → `stride = 1`
- `25..48` → `stride = 2`
- `49..96` → `stride = 4`
- `> 96` → `stride = 6`

## Performance & tuning

- **Scaling**: Strided checkpoints and window sampling reduce the number of penalty terms. By default, the rule scales weights by `stride` and `cluster_stride` to keep tuning closer to legacy magnitudes. Disable with `scale_mode=\"none\"` (or set `scale_by_stride=False` / `scale_by_cluster_stride=False`) when you want raw, unscaled penalties.
- **Zero-count skip**: If a panel target count for an angle is `0`, RegularDistribution skips penalties for that angle. This reduces model size without changing feasibility (Basic Mode exact counts already force zero). Disable with `disable_zero_skip=True`.

## Examples

Legacy behavior:

```python
RegularDistributionRule(
    RuleConfig(
        mode="SOFT",
        weight=1,
        params={"impl": "legacy"}
    )
)
```

Strided with manual stride:

```python
RegularDistributionRule(
    RuleConfig(
        mode="SOFT",
        weight=1,
        params={"impl": "strided", "stride": 4, "cluster_stride": 4}
    )
)
```

## Tests

Fast unit tests (excluding gap/slow):

```bash
python -m pytest -q -m "not gap and not slow"
```

## Benchmark

Run the legacy vs strided comparison:

```bash
python tools/bench_regular_distribution.py --cases small,medium --time-limit 5
```

To run CP-SAT search instead of fixed-grid evaluation:

```bash
python tools/bench_regular_distribution.py --cases small,medium --time-limit 5 --search
```

Optional flags:
- `--no-scale`: disable stride-based scaling in strided runs.
- `--no-zero-skip`: disable skipping angles with target count `0`.

Output JSON is written to:

```
artifacts/bench_regular_distribution/bench_summary.json
```
