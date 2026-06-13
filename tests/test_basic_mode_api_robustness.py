import random

import pytest

from sst.api.basic_mode_service import solve_basic_mode
from tests.utils import counts_per_panel, drop_monotonic


pytestmark = pytest.mark.robustness


def _random_feasible_panels(rng, panel_count=3):
    # Build a feasible grid by assigning a single angle per row and dropping rows
    # after each panel's thickness. This guarantees row-wise subset feasibility.
    T = []
    last_t = None
    for _ in range(panel_count):
        t = rng.randint(2, 5) if last_t is None else rng.randint(1, last_t)
        T.append(t)
        last_t = t
    R = max(T)
    angles = ["0", "90", "+45", "-45"]
    grid = []
    for r in range(R):
        angle = rng.choice(angles)
        row = []
        for p in range(panel_count):
            row.append(angle if r < T[p] else "DROP")
        grid.append(row)
    counts = counts_per_panel(grid)
    panels = []
    for idx, panel_counts in enumerate(counts):
        panels.append(
            {
                "name": f"P{idx + 1}",
                "count0": panel_counts["0"],
                "count90": panel_counts["90"],
                "count45": panel_counts["+45"],
                "countm45": panel_counts["-45"],
            }
        )
    return panels


def test_basic_mode_random_small_instances():
    rng = random.Random(0)
    for _ in range(5):
        panels = _random_feasible_panels(rng, panel_count=3)
        request = {
            "panels": panels,
            "rules": [],
            "solve": {
                "mode": "single_best",
                "time_limit_s": 0.15,
                "slice_time_s": 0.05,
                "deterministic": True,
                "num_search_workers": 1,
                "random_seed": 1,
            },
        }
        response = solve_basic_mode(request)
        data = response.to_dict()
        assert data["status"] == "OK"
        assert data["solutions"]
        grid = data["solutions"][0]["grid"]
        assert drop_monotonic(grid)
        expected = [
            {
                "0": p["count0"],
                "90": p["count90"],
                "+45": p["count45"],
                "-45": p["countm45"],
            }
            for p in panels
        ]
        assert counts_per_panel(grid) == expected
