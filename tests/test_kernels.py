import pytest

from sst_cp_sat import validate_solution
from sst_scoring import score_sst

from tests.utils import drop_monotonic, is_balanced, is_symmetric, max_contiguity


@pytest.mark.unit
def test_symmetry_mirror_kernel():
    symmetric = [
        ["+45", "+45"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["+45", "+45"],
    ]
    asymmetric = [
        ["+45", "+45"],
        ["0", "DROP"],
        ["90", "DROP"],
        ["+45", "+45"],
    ]
    assert is_symmetric(symmetric)
    assert not is_symmetric(asymmetric)


@pytest.mark.unit
def test_balance_kernel():
    balanced = [
        ["+45"],
        ["-45"],
        ["0"],
        ["90"],
    ]
    unbalanced = [
        ["+45"],
        ["+45"],
        ["0"],
        ["90"],
    ]
    assert is_balanced(balanced)
    assert not is_balanced(unbalanced)


@pytest.mark.unit
def test_contiguity_kernel():
    grid = [
        ["0"],
        ["0"],
        ["DROP"],
        ["0"],
        ["90"],
        ["90"],
    ]
    assert max_contiguity(grid) == 2


@pytest.mark.unit
def test_disorientation_violation_count():
    grid = [
        ["0"],
        ["90"],
        ["0"],
    ]
    metrics = score_sst(grid, band_k=None)
    assert metrics.total_0_90 == 2


@pytest.mark.unit
def test_max_grouping_detection_kernel():
    grid = [
        ["0"],
        ["0"],
        ["0"],
        ["90"],
        ["90"],
    ]
    assert max_contiguity(grid) == 3


@pytest.mark.unit
def test_drop_monotonic_kernel():
    grid_ok = [
        ["0", "0"],
        ["DROP", "DROP"],
    ]
    grid_bad = [
        ["DROP", "0"],
        ["DROP", "DROP"],
    ]
    assert drop_monotonic(grid_ok)
    assert not drop_monotonic(grid_bad)


@pytest.mark.unit
def test_lock_semantics_kernel():
    grid = [
        ["0", "0"],
        ["90", "DROP"],
    ]
    T = [2, 1]
    locks = {(0, 1): "0", (1, 1): "DROP"}
    assert validate_solution(T, grid, locks=locks) == []
    errors = validate_solution(T, grid, locks={(0, 1): "90"})
    assert any("Lock mismatch" in err for err in errors)
