from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Mapping, Sequence

from sst.leaderboard import signature_from_grid

from .materials import (
    compute_panel_physical_thickness,
    matrix_unit_labels,
    modulus_unit_scale,
    length_unit_scale,
    resolve_material_card_for_ply,
    validate_materials_config,
)
from .types import AbdReport


ANGLE_DEGREES = {
    "0": 0.0,
    "90": 90.0,
    "+45": 45.0,
    "-45": -45.0,
}

_THREE_KEYS = (
    ("11", "12", "16"),
    ("12", "22", "26"),
    ("16", "26", "66"),
)


def compute_abd_report(
    *,
    grid: list[list[str]],
    panel_names: list[str],
    materials: dict[str, Any],
) -> AbdReport:
    normalized_grid = _normalize_grid(grid)
    width = len(normalized_grid[0])
    resolved_panel_names = _normalize_panel_names(panel_names, width)
    panel_ply_counts = {
        resolved_panel_names[idx]: sum(
            1 for row in normalized_grid if row[idx] != "DROP"
        )
        for idx in range(width)
    }

    validation = validate_materials_config(
        materials,
        panel_names=resolved_panel_names,
        panel_ply_counts=panel_ply_counts,
    )
    if validation.errors:
        raise ValueError("; ".join(validation.errors))

    units = validation.normalized["units"]
    unit_labels = matrix_unit_labels(units)
    matrix_divisors = {
        "Qbar": modulus_unit_scale(unit_labels["modulus"]),
        "A": modulus_unit_scale(unit_labels["modulus"])
        * length_unit_scale(unit_labels["length"]),
        "B": modulus_unit_scale(unit_labels["modulus"])
        * (length_unit_scale(unit_labels["length"]) ** 2),
        "D": modulus_unit_scale(unit_labels["modulus"])
        * (length_unit_scale(unit_labels["length"]) ** 3),
        "ABD": None,
        "length": length_unit_scale(unit_labels["length"]),
    }

    report_cards = []
    for card in validation.normalized.get("cards", []):
        if not isinstance(card, dict):
            continue
        report_cards.append(dict(card))

    panel_results: List[Dict[str, Any]] = []
    ply_results: List[Dict[str, Any]] = []

    for panel_idx, panel_name in enumerate(resolved_panel_names):
        active_rows = [
            row_idx
            for row_idx, row in enumerate(normalized_grid)
            if row[panel_idx] != "DROP"
        ]
        panel_plies = []
        for ply_number, row_idx in enumerate(active_rows, start=1):
            angle = normalized_grid[row_idx][panel_idx]
            card = resolve_material_card_for_ply(
                validation.normalized,
                panel_name=panel_name,
                ply_number=ply_number,
            )
            card_id = str(card.get("id") or "")
            canonical_card = dict(validation.canonical_cards_by_id.get(card_id) or {})
            if not canonical_card:
                raise ValueError(f"Missing canonical card for '{card_id}'.")
            panel_plies.append(
                {
                    "panel_name": panel_name,
                    "panel_index": panel_idx,
                    "ply_number": ply_number,
                    "angle": angle,
                    "card_id": card_id,
                    "card_name": str(card.get("name") or card_id),
                    "thickness": float(canonical_card["ply_thickness"]),
                    "Qbar": _transformed_reduced_stiffness(
                        angle_deg=float(ANGLE_DEGREES[angle]),
                        E1=float(canonical_card["E1"]),
                        E2=float(canonical_card["E2"]),
                        G12=float(canonical_card["G12"]),
                        nu12=float(canonical_card["nu12"]),
                        nu21=float(canonical_card["nu21"]),
                    ),
                }
            )

        total_thickness = sum(float(ply["thickness"]) for ply in panel_plies)
        z_top = total_thickness / 2.0
        A = _zero_3x3()
        B = _zero_3x3()
        D = _zero_3x3()
        cards_used: List[str] = []
        panel_override_card_id = _panel_override_card_id(
            validation.normalized, panel_name
        )

        for ply in panel_plies:
            t = float(ply["thickness"])
            z_bottom = z_top - t
            z_mid = (z_top + z_bottom) / 2.0
            delta_A = _scale_3x3(ply["Qbar"], z_top - z_bottom)
            delta_B = _scale_3x3(ply["Qbar"], 0.5 * ((z_top**2) - (z_bottom**2)))
            delta_D = _scale_3x3(ply["Qbar"], ((z_top**3) - (z_bottom**3)) / 3.0)

            A = _add_3x3(A, delta_A)
            B = _add_3x3(B, delta_B)
            D = _add_3x3(D, delta_D)
            cumulative_abd = _assemble_abd(A, B, D)

            ply_results.append(
                {
                    "panel_name": panel_name,
                    "ply_number": int(ply["ply_number"]),
                    "angle": str(ply["angle"]),
                    "card_id": str(ply["card_id"]),
                    "thickness": _convert_length(
                        float(ply["thickness"]), matrix_divisors["length"]
                    ),
                    "z_top": _convert_length(z_top, matrix_divisors["length"]),
                    "z_mid": _convert_length(z_mid, matrix_divisors["length"]),
                    "z_bottom": _convert_length(z_bottom, matrix_divisors["length"]),
                    "Qbar": _convert_3x3(ply["Qbar"], matrix_divisors["Qbar"]),
                    "delta_A": _convert_3x3(delta_A, matrix_divisors["A"]),
                    "delta_B": _convert_3x3(delta_B, matrix_divisors["B"]),
                    "delta_D": _convert_3x3(delta_D, matrix_divisors["D"]),
                    "cumulative_ABD": _convert_abd(cumulative_abd, matrix_divisors),
                }
            )
            if str(ply["card_id"]) not in cards_used:
                cards_used.append(str(ply["card_id"]))
            z_top = z_bottom

        panel_results.append(
            {
                "panel_name": panel_name,
                "ply_count": len(panel_plies),
                "total_thickness": _convert_length(
                    total_thickness, matrix_divisors["length"]
                ),
                "A": _convert_3x3(A, matrix_divisors["A"]),
                "B": _convert_3x3(B, matrix_divisors["B"]),
                "D": _convert_3x3(D, matrix_divisors["D"]),
                "ABD": _convert_abd(_assemble_abd(A, B, D), matrix_divisors),
                "cards_used": cards_used,
                "base_card_id": str(validation.normalized.get("global_card_id") or ""),
                "panel_override_card_id": panel_override_card_id,
                "ply_override_count": _panel_ply_override_count(
                    validation.normalized, panel_name
                ),
            }
        )

    warnings = list(validation.warnings)
    physical_thicknesses = [
        compute_panel_physical_thickness(
            validation.normalized,
            panel_name=panel_name,
            ply_count=panel_ply_counts.get(panel_name, 0),
        )
        for panel_name in resolved_panel_names
    ]
    for idx in range(len(physical_thicknesses) - 1):
        if physical_thicknesses[idx] + 1e-15 < physical_thicknesses[idx + 1]:
            warnings.append(
                f"Selected stack physical thickness order differs between {resolved_panel_names[idx]} "
                f"and {resolved_panel_names[idx + 1]}."
            )

    return AbdReport(
        units={
            "modulus": unit_labels["modulus"],
            "length": unit_labels["length"],
            "Qbar": unit_labels["Qbar"],
            "thickness": unit_labels["thickness"],
            "z": unit_labels["z"],
            "A": unit_labels["A"],
            "B": unit_labels["B"],
            "D": unit_labels["D"],
        },
        cards=report_cards,
        panel_results=panel_results,
        ply_results=ply_results,
        warnings=warnings,
        solution_signature=signature_from_grid(normalized_grid),
    )


def _normalize_grid(grid: Sequence[Sequence[Any]]) -> List[List[str]]:
    if not isinstance(grid, list) or not grid:
        raise ValueError("grid must be a non-empty matrix.")
    width = len(grid[0])
    if width <= 0:
        raise ValueError("grid must have at least one panel.")
    normalized: List[List[str]] = []
    for row_idx, row in enumerate(grid):
        if not isinstance(row, list) or len(row) != width:
            raise ValueError(f"grid row {row_idx + 1} has inconsistent width.")
        out_row: List[str] = []
        for col_idx, value in enumerate(row):
            token = str(value)
            if token not in {"0", "90", "+45", "-45", "DROP"}:
                raise ValueError(
                    f"Invalid grid value at row {row_idx + 1}, col {col_idx + 1}: {token}"
                )
            out_row.append(token)
        normalized.append(out_row)
    return normalized


def _normalize_panel_names(panel_names: Sequence[Any], width: int) -> List[str]:
    if isinstance(panel_names, list) and len(panel_names) == width:
        return [str(name) for name in panel_names]
    return [f"P{i + 1}" for i in range(width)]


def _transformed_reduced_stiffness(
    *,
    angle_deg: float,
    E1: float,
    E2: float,
    G12: float,
    nu12: float,
    nu21: float,
) -> List[List[float]]:
    denom = 1.0 - (nu12 * nu21)
    if denom <= 0.0:
        raise ValueError("Invalid orthotropic lamina: 1 - nu12*nu21 must be > 0.")

    q11 = E1 / denom
    q22 = E2 / denom
    q12 = nu12 * E2 / denom
    q66 = G12

    theta = math.radians(angle_deg)
    m = math.cos(theta)
    n = math.sin(theta)
    m2 = m * m
    n2 = n * n
    m4 = m2 * m2
    n4 = n2 * n2

    q11b = q11 * m4 + 2.0 * (q12 + 2.0 * q66) * m2 * n2 + q22 * n4
    q22b = q11 * n4 + 2.0 * (q12 + 2.0 * q66) * m2 * n2 + q22 * m4
    q12b = (q11 + q22 - 4.0 * q66) * m2 * n2 + q12 * (m4 + n4)
    q16b = (q11 - q12 - 2.0 * q66) * (m**3) * n - (q22 - q12 - 2.0 * q66) * m * (n**3)
    q26b = (q11 - q12 - 2.0 * q66) * m * (n**3) - (q22 - q12 - 2.0 * q66) * (m**3) * n
    q66b = (q11 + q22 - 2.0 * q12 - 2.0 * q66) * m2 * n2 + q66 * (m4 + n4)

    return [
        [q11b, q12b, q16b],
        [q12b, q22b, q26b],
        [q16b, q26b, q66b],
    ]


def _panel_override_card_id(
    materials: Mapping[str, Any], panel_name: str
) -> str | None:
    for entry in materials.get("panel_overrides", []):
        if not isinstance(entry, dict):
            continue
        if str(entry.get("panel_name") or "") == str(panel_name):
            return str(entry.get("card_id") or "")
    return None


def _panel_ply_override_count(materials: Mapping[str, Any], panel_name: str) -> int:
    return sum(
        1
        for entry in materials.get("ply_overrides", [])
        if isinstance(entry, dict)
        and str(entry.get("panel_name") or "") == str(panel_name)
    )


def _zero_3x3() -> List[List[float]]:
    return [[0.0, 0.0, 0.0] for _ in range(3)]


def _add_3x3(
    left: Iterable[Iterable[float]], right: Iterable[Iterable[float]]
) -> List[List[float]]:
    left_rows = [list(row) for row in left]
    right_rows = [list(row) for row in right]
    out: List[List[float]] = []
    for row_idx in range(3):
        out_row: List[float] = []
        for col_idx in range(3):
            out_row.append(
                float(left_rows[row_idx][col_idx]) + float(right_rows[row_idx][col_idx])
            )
        out.append(out_row)
    return out


def _scale_3x3(matrix: Iterable[Iterable[float]], scalar: float) -> List[List[float]]:
    rows = [list(row) for row in matrix]
    out: List[List[float]] = []
    for row_idx in range(3):
        out.append(
            [float(rows[row_idx][col_idx]) * float(scalar) for col_idx in range(3)]
        )
    return out


def _assemble_abd(
    A: Iterable[Iterable[float]],
    B: Iterable[Iterable[float]],
    D: Iterable[Iterable[float]],
) -> List[List[float]]:
    a_rows = [list(row) for row in A]
    b_rows = [list(row) for row in B]
    d_rows = [list(row) for row in D]
    return [
        [
            a_rows[0][0],
            a_rows[0][1],
            a_rows[0][2],
            b_rows[0][0],
            b_rows[0][1],
            b_rows[0][2],
        ],
        [
            a_rows[1][0],
            a_rows[1][1],
            a_rows[1][2],
            b_rows[1][0],
            b_rows[1][1],
            b_rows[1][2],
        ],
        [
            a_rows[2][0],
            a_rows[2][1],
            a_rows[2][2],
            b_rows[2][0],
            b_rows[2][1],
            b_rows[2][2],
        ],
        [
            b_rows[0][0],
            b_rows[0][1],
            b_rows[0][2],
            d_rows[0][0],
            d_rows[0][1],
            d_rows[0][2],
        ],
        [
            b_rows[1][0],
            b_rows[1][1],
            b_rows[1][2],
            d_rows[1][0],
            d_rows[1][1],
            d_rows[1][2],
        ],
        [
            b_rows[2][0],
            b_rows[2][1],
            b_rows[2][2],
            d_rows[2][0],
            d_rows[2][1],
            d_rows[2][2],
        ],
    ]


def _convert_length(value: float, divisor: float) -> float:
    return _clean_float(float(value) / float(divisor))


def _convert_3x3(
    matrix: Iterable[Iterable[float]], divisor: float
) -> List[List[float]]:
    rows = [list(row) for row in matrix]
    out: List[List[float]] = []
    for row_idx in range(3):
        out.append(
            [
                _clean_float(float(rows[row_idx][col_idx]) / float(divisor))
                for col_idx in range(3)
            ]
        )
    return out


def _convert_abd(
    matrix: Iterable[Iterable[float]], divisors: Mapping[str, float | None]
) -> List[List[float]]:
    rows = [list(row) for row in matrix]
    out: List[List[float]] = []
    for row_idx in range(6):
        converted_row: List[float] = []
        for col_idx in range(6):
            if row_idx < 3 and col_idx < 3:
                divisor = float(divisors["A"] or 1.0)
            elif row_idx >= 3 and col_idx >= 3:
                divisor = float(divisors["D"] or 1.0)
            else:
                divisor = float(divisors["B"] or 1.0)
            converted_row.append(_clean_float(float(rows[row_idx][col_idx]) / divisor))
        out.append(converted_row)
    return out


def _clean_float(value: float) -> float:
    if abs(value) < 1e-12:
        return 0.0
    return float(value)
