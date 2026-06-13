from __future__ import annotations

from sst.abd import default_materials_config
from sst.reporting.external_evaluator import evaluate_sst_detailed


def _baseline_grid() -> list[list[str]]:
    return [
        ["+45", "+45"],
        ["-45", "-45"],
        ["0", "0"],
        ["0", "0"],
        ["-45", "-45"],
        ["+45", "+45"],
    ]


def _material_coupling_grid() -> list[list[str]]:
    return [
        ["+45", "+45"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
    ]


def _rule_by_id(report, rule_id: str):
    for entry in report.rule_evaluations:
        if entry.rule_id == rule_id:
            return entry
    raise AssertionError(f"Rule not found: {rule_id}")


def test_external_evaluator_adds_material_diagnostics_only_when_materials_exist() -> (
    None
):
    without_materials = evaluate_sst_detailed(
        grid=_baseline_grid(),
        panel_names=["P1", "P2"],
        language="en",
    )
    with_materials = evaluate_sst_detailed(
        grid=_baseline_grid(),
        panel_names=["P1", "P2"],
        materials=default_materials_config(),
        language="en",
    )

    assert "MaterialCouplingDiagnostics" not in {
        entry.rule_id for entry in without_materials.rule_evaluations
    }
    assert "MaterialCouplingDiagnostics" in {
        entry.rule_id for entry in with_materials.rule_evaluations
    }
    assert without_materials.metadata.get("materials_provided") is False
    assert with_materials.metadata.get("materials_provided") is True
    assert "material_diagnostics" in with_materials.metadata
    assert "material_diagnostics" in with_materials.artifacts


def test_material_diagnostics_localize_and_penalize_coupled_layouts() -> None:
    good_report = evaluate_sst_detailed(
        grid=_baseline_grid(),
        panel_names=["P1", "P2"],
        materials=default_materials_config(),
        language="en",
    )
    bad_report = evaluate_sst_detailed(
        grid=_material_coupling_grid(),
        panel_names=["P1", "P2"],
        materials=default_materials_config(),
        language="en",
    )

    good_rule = _rule_by_id(good_report, "MaterialCouplingDiagnostics")
    bad_rule = _rule_by_id(bad_report, "MaterialCouplingDiagnostics")

    assert float(bad_rule.score_0_100) < float(good_rule.score_0_100)
    assert bad_rule.findings
    assert any("A16/A26" in finding.message for finding in bad_rule.findings)
    assert any(
        "B-matrix coupling ratio" in finding.message for finding in bad_rule.findings
    )
    assert any(
        "D16/D26 coupling ratio" in finding.message for finding in bad_rule.findings
    )
    assert bad_rule.display_name == "Rule 13 - Material Coupling Diagnostics"
