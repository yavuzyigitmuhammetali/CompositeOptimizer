from __future__ import annotations

from sst.abd import default_materials_config
from sst.reporting import evaluate_sst_edit_delta


def _baseline_grid() -> list[list[str]]:
    return [
        ["+45", "+45"],
        ["-45", "-45"],
        ["0", "0"],
        ["0", "0"],
        ["-45", "-45"],
        ["+45", "+45"],
    ]


def _edited_grid() -> list[list[str]]:
    return [
        ["+45", "+45"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
    ]


def test_edit_audit_delta_reports_rule_changes_tradeoffs_and_highlights() -> None:
    delta = evaluate_sst_edit_delta(
        baseline_grid=_baseline_grid(),
        current_grid=_edited_grid(),
        panel_names=["P1", "P2"],
        materials=default_materials_config(),
        language="en",
    )

    assert delta.summary_counts["changed_rules"] > 0
    assert delta.summary_counts["worsened_rules"] > 0
    assert delta.highlight_cells

    by_rule = {item.rule_id: item for item in delta.rule_deltas}
    assert "MaterialCouplingDiagnostics" in by_rule
    assert "MaxGrouping" in by_rule
    assert "InterlaminarDisorientation" in by_rule

    material_delta = by_rule["MaterialCouplingDiagnostics"]
    assert material_delta.trend == "worsened"
    assert "A16/A26 changed from" in material_delta.summary
    assert "D16/D26" in material_delta.summary

    grouping_delta = by_rule["MaxGrouping"]
    disorientation_delta = by_rule["InterlaminarDisorientation"]
    assert "same-angle run burden" in grouping_delta.summary
    assert "disorientation findings" in disorientation_delta.summary

    assert any("Material Coupling Diagnostics" in note for note in delta.change_notes)
    assert any("same-angle run burden" in note for note in delta.change_notes)
