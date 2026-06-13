import importlib
import importlib.util

import pytest


@pytest.mark.gap
def test_gap_generate_staggered_drop_mask_missing():
    module = importlib.import_module("sst")
    if hasattr(module, "generate_staggered_drop_mask"):
        return
    pytest.fail(
        "GAP: generate_staggered_drop_mask is not implemented; drop masks are implicit in solver constraints only."
    )


@pytest.mark.gap
def test_gap_repair_functions_missing():
    spec = importlib.util.find_spec("solver.repair")
    if spec is None:
        pytest.fail(
            "GAP: repair_contiguity_lamarckian and repair_damtol_lamarckian are not present in this repo."
        )


@pytest.mark.gap
def test_gap_buckling_placement_rule_missing():
    from sst_cp_sat import BucklingPlacementRule, RuleConfig

    try:
        BucklingPlacementRule(RuleConfig(mode="SOFT", weight=1))
    except Exception as exc:
        pytest.fail(
            "GAP: buckling placement guidance (45 plies away from mid-plane) is not modeled as a rule or objective. "
            f"Error: {exc}"
        )


@pytest.mark.gap
def test_gap_lateral_bending_stiffness_rule_missing():
    from sst_cp_sat import LateralBendingRule, RuleConfig

    try:
        LateralBendingRule(RuleConfig(mode="SOFT", weight=1))
    except Exception as exc:
        pytest.fail(
            "GAP: lateral bending stiffness guidance (90 plies away from mid-plane) is not modeled as a rule or objective. "
            f"Error: {exc}"
        )


@pytest.mark.gap
def test_gap_external_two_ply_requirement_missing():
    from sst_cp_sat import ExternalPliesRule, RuleConfig

    try:
        ExternalPliesRule(
            RuleConfig(
                mode="HARD", params={"n_surface_plies": 2, "both_surfaces": True}
            )
        )
    except Exception:
        pytest.fail(
            "GAP: external plies rule does not enforce first two plies +/-45 on both surfaces."
        )


@pytest.mark.gap
def test_gap_drop_pairing_symmetry_missing():
    from sst_cp_sat import DropOffPairingRule, RuleConfig

    try:
        DropOffPairingRule(RuleConfig(mode="SOFT", weight=1))
    except Exception as exc:
        pytest.fail(
            "GAP: explicit drop pairing symmetry (balanced drop packages) is not implemented. "
            f"Error: {exc}"
        )


@pytest.mark.gap
def test_gap_general_disorientation_missing():
    from sst_cp_sat import InterlaminarShearRule, RuleConfig

    try:
        InterlaminarShearRule(RuleConfig(mode="HARD", params={"variant": "DELTA_45"}))
    except Exception:
        pytest.fail(
            "GAP: general disorientation limits beyond 0/90 adjacency are not implemented."
        )
