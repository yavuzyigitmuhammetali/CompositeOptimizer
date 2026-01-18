import threading
import time

import pytest

from sst.model.types import CountsSemantics
from sst.solve import SSTProblem, StopToken, solve_timed


pytestmark = pytest.mark.smoke


def test_stop_token_early_exit_smoke():
    problem = SSTProblem(
        T=[6, 6],
        locks={},
        targets=[
            {"0": 3, "90": 3, "+45": 0, "-45": 0},
            {"0": 2, "90": 2, "+45": 1, "-45": 1},
        ],
        rules=[],
        counts_semantics=CountsSemantics.EXACT,
        num_search_workers=1,
        random_seed=1,
    )
    stop_token = StopToken()
    result_holder = {}

    def _run():
        result_holder["result"] = solve_timed(
            problem,
            total_time_budget_s=60.0,
            per_attempt_cut_time_s=10.0,
            slice_time_s=0.1,
            stop_token=stop_token,
            deterministic=True,
            num_search_workers=1,
            base_seed=1,
        )

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    time.sleep(0.4)
    stop_token.request_stop()

    thread.join(timeout=5.0)
    if thread.is_alive():
        stop_token.request_stop()
        thread.join(timeout=5.0)
    assert not thread.is_alive(), "Stop token did not stop the solver in time."

    result = result_holder.get("result")
    assert result is not None
    assert result.elapsed_s < 5.0
    assert result.status in {
        "NO_SOLUTION_FOUND_YET",
        "FEASIBLE",
        "OPTIMAL",
        "INFEASIBLE",
        "UNKNOWN",
    }
