from __future__ import annotations

import json
import math
from pathlib import Path

from sst.abd import compute_abd_report, write_abd_csvs, write_abd_json
from sst.abd.materials import length_unit_scale, modulus_unit_scale


def _material_config(*, modulus_unit: str = "GPa") -> dict:
    scale = 1.0 if modulus_unit == "GPa" else 1000.0
    return {
        "units": {"modulus": modulus_unit, "length": "mm"},
        "cards": [
            {
                "id": "DEFAULT",
                "name": "Default UD",
                "E1": 135.0 * scale,
                "E2": 10.0 * scale,
                "G12": 5.0 * scale,
                "nu12": 0.3,
                "ply_thickness": 0.125,
            },
            {
                "id": "MAT_B",
                "name": "Panel Card",
                "E1": 120.0 * scale,
                "E2": 12.0 * scale,
                "G12": 6.0 * scale,
                "nu12": 0.28,
                "ply_thickness": 0.2,
            },
            {
                "id": "MAT_C",
                "name": "Ply Card",
                "E1": 140.0 * scale,
                "E2": 14.0 * scale,
                "G12": 7.0 * scale,
                "nu12": 0.26,
                "ply_thickness": 0.5,
            },
        ],
        "global_card_id": "DEFAULT",
        "panel_overrides": [],
        "ply_overrides": [],
    }


def _assert_near_zero_matrix(matrix: list[list[float]], tol: float = 1e-9) -> None:
    for row in matrix:
        for value in row:
            assert abs(float(value)) <= tol


def test_abd_symmetric_laminate_has_zero_b_matrix():
    report = compute_abd_report(
        grid=[["0"], ["90"], ["90"], ["0"]],
        panel_names=["P1"],
        materials=_material_config(),
    ).to_dict()

    panel = report["panel_results"][0]
    _assert_near_zero_matrix(panel["B"])
    assert panel["ABD"][0][0] > 0.0
    assert math.isclose(float(panel["A"][0][0]), float(panel["A"][1][1]), rel_tol=1e-9)
    assert math.isclose(float(panel["A"][0][2]), 0.0, abs_tol=1e-9)
    assert math.isclose(float(panel["A"][1][2]), 0.0, abs_tol=1e-9)


def test_abd_asymmetric_laminate_has_nonzero_b_matrix():
    report = compute_abd_report(
        grid=[["0"], ["90"], ["+45"]],
        panel_names=["P1"],
        materials=_material_config(),
    ).to_dict()

    panel = report["panel_results"][0]
    assert any(abs(float(value)) > 1e-9 for row in panel["B"] for value in row)


def test_abd_multi_panel_drop_is_computed_per_panel():
    report = compute_abd_report(
        grid=[
            ["0", "0"],
            ["90", "90"],
            ["90", "DROP"],
            ["0", "DROP"],
        ],
        panel_names=["P1", "P2"],
        materials=_material_config(),
    ).to_dict()

    panel1, panel2 = report["panel_results"]
    assert panel1["ply_count"] == 4
    assert panel2["ply_count"] == 2
    assert panel1["total_thickness"] > panel2["total_thickness"]
    assert panel1["A"] != panel2["A"]


def test_abd_override_precedence_and_ply_number_semantics():
    materials = _material_config()
    materials["panel_overrides"] = [{"panel_name": "P1", "card_id": "MAT_B"}]
    materials["ply_overrides"] = [
        {"panel_name": "P1", "ply_number": 2, "card_id": "MAT_C"}
    ]
    report = compute_abd_report(
        grid=[["0"], ["90"]],
        panel_names=["P1"],
        materials=materials,
    ).to_dict()

    plies = report["ply_results"]
    assert [ply["card_id"] for ply in plies] == ["MAT_B", "MAT_C"]
    assert math.isclose(
        float(report["panel_results"][0]["total_thickness"]), 0.7, rel_tol=1e-9
    )


def test_abd_unit_conversion_preserves_canonical_values():
    gpa_report = compute_abd_report(
        grid=[["0"], ["90"]],
        panel_names=["P1"],
        materials=_material_config(modulus_unit="GPa"),
    ).to_dict()
    mpa_report = compute_abd_report(
        grid=[["0"], ["90"]],
        panel_names=["P1"],
        materials=_material_config(modulus_unit="MPa"),
    ).to_dict()

    gpa_factor = modulus_unit_scale("GPa") * length_unit_scale("mm")
    mpa_factor = modulus_unit_scale("MPa") * length_unit_scale("mm")
    gpa_a11_si = float(gpa_report["panel_results"][0]["A"][0][0]) * gpa_factor
    mpa_a11_si = float(mpa_report["panel_results"][0]["A"][0][0]) * mpa_factor
    assert math.isclose(gpa_a11_si, mpa_a11_si, rel_tol=1e-9)


def test_abd_export_writes_json_and_csv(tmp_path: Path):
    report = compute_abd_report(
        grid=[["0"], ["90"]],
        panel_names=["P1"],
        materials=_material_config(),
    ).to_dict()

    json_path = tmp_path / "abd_report.json"
    write_abd_json(report, json_path)
    assert json.loads(json_path.read_text(encoding="utf-8"))["solution_signature"]

    written = write_abd_csvs(report, tmp_path)
    assert len(written) == 2
    panel_csv = (tmp_path / "abd_panels.csv").read_text(encoding="utf-8")
    ply_csv = (tmp_path / "abd_plies.csv").read_text(encoding="utf-8")
    assert "panel_name" in panel_csv
    assert "ABD_11" in panel_csv
    assert "Qbar_11" in ply_csv
