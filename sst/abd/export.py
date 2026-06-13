from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List


_THREE_LABELS = ("11", "12", "16", "22", "26", "66")
_SIX_LABELS = ("11", "12", "13", "14", "15", "16")


def _flatten_3x3(prefix: str, matrix: Iterable[Iterable[Any]]) -> Dict[str, Any]:
    rows = [list(row) for row in matrix]
    out: Dict[str, Any] = {}
    keys = (
        ("11", "12", "16"),
        ("12", "22", "26"),
        ("16", "26", "66"),
    )
    for row_idx, row_keys in enumerate(keys):
        row = rows[row_idx] if row_idx < len(rows) else []
        for col_idx, label in enumerate(row_keys):
            out[f"{prefix}_{label}"] = row[col_idx] if col_idx < len(row) else None
    return out


def _flatten_6x6(prefix: str, matrix: Iterable[Iterable[Any]]) -> Dict[str, Any]:
    rows = [list(row) for row in matrix]
    out: Dict[str, Any] = {}
    for row_idx, row_label in enumerate(_SIX_LABELS):
        row = rows[row_idx] if row_idx < len(rows) else []
        for col_idx, col_label in enumerate(_SIX_LABELS):
            out[f"{prefix}_{row_label}{col_label}"] = (
                row[col_idx] if col_idx < len(row) else None
            )
    return out


def write_abd_json(report: Dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def write_abd_csvs(report: Dict[str, Any], output_dir: Path) -> List[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    panel_path = output_dir / "abd_panels.csv"
    ply_path = output_dir / "abd_plies.csv"

    panel_rows: List[Dict[str, Any]] = []
    for entry in report.get("panel_results", []) or []:
        if not isinstance(entry, dict):
            continue
        row = {
            "panel_name": entry.get("panel_name"),
            "ply_count": entry.get("ply_count"),
            "total_thickness": entry.get("total_thickness"),
            "cards_used": ",".join(entry.get("cards_used", []) or []),
            "base_card_id": entry.get("base_card_id"),
            "panel_override_card_id": entry.get("panel_override_card_id"),
            "ply_override_count": entry.get("ply_override_count"),
        }
        row.update(_flatten_3x3("A", entry.get("A", [])))
        row.update(_flatten_3x3("B", entry.get("B", [])))
        row.update(_flatten_3x3("D", entry.get("D", [])))
        row.update(_flatten_6x6("ABD", entry.get("ABD", [])))
        panel_rows.append(row)

    ply_rows: List[Dict[str, Any]] = []
    for entry in report.get("ply_results", []) or []:
        if not isinstance(entry, dict):
            continue
        row = {
            "panel_name": entry.get("panel_name"),
            "ply_number": entry.get("ply_number"),
            "angle": entry.get("angle"),
            "card_id": entry.get("card_id"),
            "thickness": entry.get("thickness"),
            "z_top": entry.get("z_top"),
            "z_mid": entry.get("z_mid"),
            "z_bottom": entry.get("z_bottom"),
        }
        row.update(_flatten_3x3("Qbar", entry.get("Qbar", [])))
        row.update(_flatten_3x3("delta_A", entry.get("delta_A", [])))
        row.update(_flatten_3x3("delta_B", entry.get("delta_B", [])))
        row.update(_flatten_3x3("delta_D", entry.get("delta_D", [])))
        row.update(_flatten_6x6("cumulative_ABD", entry.get("cumulative_ABD", [])))
        ply_rows.append(row)

    _write_csv(panel_path, panel_rows)
    _write_csv(ply_path, ply_rows)
    return [panel_path, ply_path]


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    fieldnames: List[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
