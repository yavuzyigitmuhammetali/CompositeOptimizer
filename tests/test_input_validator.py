import pytest

from sst.model.types import RuleConfig
from sst.rules.balance import BalanceRule
from sst.rules.dropoff_pairing import DropOffPairingRule
from sst.rules.external_plies import ExternalPliesRule
from sst.rules.orientation_percentage import OrientationPercentageRule
from sst.rules.symmetry import SymmetryRule
from sst.solve.validation import InputValidator


@pytest.mark.unit
def test_validate_feasibility_targets_exceed_T():
    errors = InputValidator.validate_feasibility(
        T=[4],
        targets=[{"0": 3, "90": 2}],
    )
    assert any("targets sum" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_locked_active_exceeds_T():
    errors = InputValidator.validate_feasibility(
        T=[2, 1],
        locks={(0, 1): "0", (1, 1): "90"},
        targets=[
            {"0": 2, "90": 0, "+45": 0, "-45": 0},
            {"0": 1, "90": 0, "+45": 0, "-45": 0},
        ],
    )
    assert any("locked plies" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_locked_drop_exceeds_capacity():
    errors = InputValidator.validate_feasibility(
        T=[3],
        locks={(0, 0): "DROP", (1, 0): "DROP"},
        targets=[{"0": 3, "90": 0, "+45": 0, "-45": 0}],
    )
    assert any("available slots" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_lock_target_conflict():
    errors = InputValidator.validate_feasibility(
        T=[4],
        locks={(0, 0): "+45", (1, 0): "+45"},
        targets=[{"0": 3, "90": 0, "+45": 1, "-45": 0}],
    )
    assert any("below locked count" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_symmetry_conflict():
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[4],
        locks={(0, 0): "0", (3, 0): "90"},
        targets=[{"0": 2, "90": 2, "+45": 0, "-45": 0}],
        rules=rules,
    )
    assert any("Symmetry conflict" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_balance_conflict():
    rules = [BalanceRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[4],
        targets=[{"+45": 3, "-45": 1}],
        rules=rules,
    )
    assert any("balance targets mismatch" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_orientation_min_pct_impossible():
    rules = [
        OrientationPercentageRule(
            RuleConfig(mode="HARD", params={"min_pct": 0.4})
        )
    ]
    errors = InputValidator.validate_feasibility(
        T=[10],
        targets=[{"0": 4, "90": 2, "+45": 2, "-45": 2}],
        rules=rules,
    )
    assert any("min_pct requirements exceed" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_ok():
    rules = [
        SymmetryRule(RuleConfig(mode="HARD")),
        BalanceRule(RuleConfig(mode="HARD")),
    ]
    errors = InputValidator.validate_feasibility(
        T=[4],
        targets=[{"+45": 2, "-45": 2}],
        rules=rules,
    )
    assert errors == []


@pytest.mark.unit
def test_validate_feasibility_monotonic_lock_conflict():
    errors = InputValidator.validate_feasibility(
        T=[3, 2],
        locks={(0, 0): "DROP", (0, 1): "0"},
        targets=[
            {"0": 1, "90": 1, "+45": 1, "-45": 0},
            {"0": 1, "90": 1, "+45": 0, "-45": 0},
        ],
    )
    assert any("Monotonicity conflict" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_monotonic_capacity_conflict():
    errors = InputValidator.validate_feasibility(
        T=[4, 3],
        locks={(0, 0): "DROP", (1, 0): "DROP"},
        targets=[
            {"0": 2, "90": 2, "+45": 0, "-45": 0},
            {"0": 2, "90": 1, "+45": 0, "-45": 0},
        ],
    )
    assert any("available slots" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_symmetry_even_T_required():
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[4, 3],
        targets=[
            {"0": 2, "90": 2, "+45": 0, "-45": 0},
            {"0": 1, "90": 1, "+45": 1, "-45": 0},
        ],
        rules=rules,
    )
    assert any("hard symmetry requires even T" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_symmetry_midplane_parity():
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[5],
        locks={(2, 0): "DROP"},
        targets=[{"0": 3, "90": 2, "+45": 0, "-45": 0}],
        rules=rules,
    )
    assert any("mid-plane row locked DROP" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_symmetry_target_parity():
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[4],
        targets=[{"+45": 1, "-45": 1, "0": 1, "90": 1}],
        rules=rules,
    )
    assert any("must be even under hard symmetry" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_symmetry_locked_active_exceeds_T():
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[4, 2],
        locks={(0, 1): "0", (1, 1): "90"},
        targets=[
            {"0": 2, "90": 2, "+45": 0, "-45": 0},
            {"0": 1, "90": 1, "+45": 0, "-45": 0},
        ],
        rules=rules,
    )
    assert any("locked plies" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_balance_fixed_targets_parity():
    rules = [BalanceRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[5],
        targets=[{"0": 1, "90": 1, "+45": 2, "-45": 1}],
        rules=rules,
    )
    assert any("balance targets mismatch" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_drop_pairing_symmetry_conflict():
    rules = [
        SymmetryRule(RuleConfig(mode="HARD")),
        DropOffPairingRule(RuleConfig(mode="HARD")),
    ]
    errors = InputValidator.validate_feasibility(
        T=[4, 2],
        targets=[
            {"0": 0, "90": 0, "+45": 2, "-45": 2},
            {"0": 2, "90": 0, "+45": 0, "-45": 0},
        ],
        rules=rules,
    )
    assert any("drop-off balance" in err.lower() or "drop-off" in err.lower() for err in errors)


@pytest.mark.unit
def test_validate_feasibility_panel_ordering():
    errors = InputValidator.validate_feasibility(
        T=[3, 4],
        targets=[
            {"0": 1, "90": 1, "+45": 1, "-45": 0},
            {"0": 2, "90": 1, "+45": 1, "-45": 0},
        ],
    )
    assert any("Panel ordering invalid" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_symmetry_odd_valid_midplane_90():
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[5],
        targets=[{"0": 2, "90": 3, "+45": 0, "-45": 0}],
        rules=rules,
    )
    assert errors == []


@pytest.mark.unit
def test_validate_feasibility_symmetry_odd_invalid_pm45():
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[5],
        targets=[{"0": 2, "90": 1, "+45": 1, "-45": 1}],
        rules=rules,
    )
    assert any("target +45" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_symmetry_odd_midplane_conflict():
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    errors = InputValidator.validate_feasibility(
        T=[5, 3],
        targets=[
            {"0": 3, "90": 2, "+45": 0, "-45": 0},
            {"0": 2, "90": 1, "+45": 0, "-45": 0},
        ],
        rules=rules,
    )
    assert any("mid-plane angle" in err for err in errors)


@pytest.mark.unit
def test_validate_feasibility_external_plies_requires_two_plies():
    rules = [
        ExternalPliesRule(
            RuleConfig(
                mode="SOFT",
                params={"n_surface_plies": 2, "order_plus_minus": True},
            )
        )
    ]
    errors = InputValidator.validate_feasibility(
        T=[1],
        targets=[{"+45": 1}],
        rules=rules,
    )
    assert any(
        "ExternalPlies requires at least 2 plies per panel. Panel 0 has T=1."
        in err
        for err in errors
    )


@pytest.mark.unit
def test_validate_feasibility_external_plies_requires_order():
    rules = [
        ExternalPliesRule(
            RuleConfig(
                mode="SOFT",
                params={
                    "n_surface_plies": 2,
                    "order_plus_minus": False,
                    "order_minus_plus": False,
                },
            )
        )
    ]
    errors = InputValidator.validate_feasibility(
        T=[2],
        targets=[{"+45": 1, "-45": 1}],
        rules=rules,
    )
    assert any("ExternalPlies requires at least one allowed order" in err for err in errors)
