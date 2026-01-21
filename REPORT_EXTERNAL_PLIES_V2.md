# ExternalPlies V2 + NoSurfaceDrop Split

## What changed
- ExternalPlies is now angle-only: it enforces the first two external plies as a +/-45 pair with configurable order(s).
- DROP semantics moved to a new NoSurfaceDrop rule (hard or soft).
- Legacy params `require_no_drop`, `allowed_surface_angles`, `forbid_surface_0_90` are deprecated; Basic Mode migrates `require_no_drop` to NoSurfaceDrop(HARD).
- Soft scoring now separates: L1 bad (0/90), L2 bad (0/90), and wrong pair/order.

## How to run correctness tests
- Full fast suite (excludes gap + slow):
  - `python -m pytest -q -m "not gap and not slow"`
- All non-gap tests:
  - `python -m pytest -q -m "not gap"`
- Targeted new tests:
  - `python -m pytest -q tests/test_external_plies_v2.py tests/test_no_surface_drop.py tests/test_surface_rules_integration.py`

## How to run performance benchmark
- Slow tests (includes surface rules benchmark):
  - `python -m pytest -q -m slow`
- Quality gate (includes surface rules benchmark artifact):
  - `python tools/quality_gate.py --skip-gap`

## Example Basic Mode rule config
```json
[
  {
    "name": "ExternalPlies",
    "mode": "HARD",
    "params": {
      "n_surface_plies": 2,
      "both_surfaces": true,
      "allowed_orders": ["+45/-45", "-45/+45"]
    }
  },
  {
    "name": "NoSurfaceDrop",
    "mode": "HARD",
    "params": {
      "n_surface": 2,
      "profile": "linear"
    }
  }
]
```
