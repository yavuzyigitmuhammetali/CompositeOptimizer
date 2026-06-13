from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from PySide6.QtCore import QCoreApplication

ANGLE_TOKENS: Tuple[str, ...] = ("0", "90", "+45", "-45")
DROP_TOKEN = "DROP"
NULL_TOKEN = "NULL"
PAINT_TOOLS: Tuple[str, ...] = ("+45", "-45", "0", "90", "DROP", "NULL")


@dataclass(frozen=True)
class PaintState:
    explicit_cells: List[Dict[str, Any]]
    derived_grid: List[List[Optional[str]]]
    lock_map: Dict[Tuple[int, int], str]
    lock_payload: List[Dict[str, Any]]
    errors: List[str]


def _paint_tr(source: str) -> str:
    return QCoreApplication.translate("PaintGridValidation", source)


def normalize_tool_value(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, int):
        if value == 0:
            return "0"
        if value == 90:
            return "90"
        if value == 45:
            return "+45"
        if value == -45:
            return "-45"
        raise ValueError(_paint_tr("Unknown tool value: {value}").format(value=value))
    text = str(value).strip().upper()
    if not text or text == NULL_TOKEN:
        return None
    if text == DROP_TOKEN:
        return DROP_TOKEN
    if text in {"0", "90", "+45", "-45"}:
        return text
    raise ValueError(_paint_tr("Unknown tool value: {value}").format(value=value))


def _coerce_non_negative_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except Exception:
        return None
    if parsed < 0:
        return None
    return parsed


def _panel_thickness(panel: Mapping[str, Any]) -> int:
    if "thickness" in panel:
        try:
            return max(0, int(panel.get("thickness", 0) or 0))
        except Exception:
            pass
    total = 0
    for field in ("count0", "count90", "count45", "countm45"):
        try:
            total += max(0, int(panel.get(field, 0) or 0))
        except Exception:
            continue
    return total


def _sorted_explicit(cells: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(
        (dict(cell) for cell in cells),
        key=lambda item: (
            int(item.get("row", 0)),
            int(item.get("panel", 0)),
            str(item.get("value", "")),
        ),
    )


def sanitize_explicit_cells(
    explicit_cells: Any,
    *,
    rows: int,
    panel_count: int,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    if explicit_cells is None:
        return [], []
    if not isinstance(explicit_cells, list):
        return [], [_paint_tr("Explicit paint data must be a list.")]

    errors: List[str] = []
    dedup: Dict[Tuple[int, int], str] = {}

    for idx, entry in enumerate(explicit_cells):
        if not isinstance(entry, Mapping):
            errors.append(
                _paint_tr("Explicit paint entry {index} must be an object.").format(
                    index=idx
                )
            )
            continue
        row = _coerce_non_negative_int(entry.get("row"))
        panel = _coerce_non_negative_int(entry.get("panel"))
        if row is None or panel is None:
            errors.append(
                _paint_tr(
                    "Explicit paint entry {index} must include non-negative row/panel."
                ).format(index=idx)
            )
            continue
        if row >= rows or panel >= panel_count:
            errors.append(
                _paint_tr(
                    "Explicit paint entry {index} is out of bounds: row={row}, panel={panel}."
                ).format(index=idx, row=row, panel=panel)
            )
            continue
        try:
            token = normalize_tool_value(entry.get("value"))
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if token is None:
            continue
        key = (row, panel)
        existing = dedup.get(key)
        if existing is not None and existing != token:
            errors.append(
                _paint_tr(
                    "Conflicting explicit paint at row={row}, panel={panel}: {existing} vs {token}."
                ).format(row=row, panel=panel, existing=existing, token=token)
            )
            continue
        dedup[key] = token

    cleaned = [
        {"row": r, "panel": p, "value": value}
        for (r, p), value in sorted(
            dedup.items(), key=lambda item: (item[0][0], item[0][1])
        )
    ]
    return cleaned, errors


def _assign_cell(
    grid: List[List[Optional[str]]],
    *,
    row: int,
    panel: int,
    value: str,
    errors: List[str],
) -> None:
    current = grid[row][panel]
    if current is None:
        grid[row][panel] = value
        return
    if current != value:
        errors.append(
            _paint_tr(
                "Paint conflict at row={row}, panel={panel}: {current} vs {value}."
            ).format(
                row=row,
                panel=panel,
                current=current,
                value=value,
            )
        )


def derive_grid_from_explicit(
    explicit_cells: Sequence[Dict[str, Any]],
    *,
    rows: int,
    panel_count: int,
) -> Tuple[List[List[Optional[str]]], List[str]]:
    grid: List[List[Optional[str]]] = [
        [None for _ in range(panel_count)] for _ in range(rows)
    ]
    errors: List[str] = []

    for cell in _sorted_explicit(explicit_cells):
        row = int(cell["row"])
        panel = int(cell["panel"])
        value = str(cell["value"])
        if value == DROP_TOKEN:
            for p in range(panel, panel_count):
                _assign_cell(grid, row=row, panel=p, value=DROP_TOKEN, errors=errors)
            continue
        for p in range(0, panel + 1):
            _assign_cell(grid, row=row, panel=p, value=value, errors=errors)

    return grid, errors


def _symmetry_hard_enabled(rules_config: Optional[Sequence[Dict[str, Any]]]) -> bool:
    if not rules_config:
        return False
    for rule in rules_config:
        if not isinstance(rule, Mapping):
            continue
        name = str(rule.get("name") or "").strip().lower()
        if name != "symmetry":
            continue
        if not bool(rule.get("enabled", True)):
            continue
        mode = str(rule.get("mode") or "SOFT").strip().upper()
        if mode == "HARD":
            return True
    return False


def _quick_validate(
    *,
    grid: List[List[Optional[str]]],
    panels: Sequence[Dict[str, Any]],
    rules_config: Optional[Sequence[Dict[str, Any]]] = None,
) -> List[str]:
    errors: List[str] = []
    if not panels:
        return errors

    row_count = len(grid)
    panel_count = len(panels)
    if panel_count == 0:
        return errors

    targets: List[Dict[str, int]] = []
    thicknesses: List[int] = []
    for panel in panels:
        targets.append(
            {
                "0": int(panel.get("count0", 0) or 0),
                "90": int(panel.get("count90", 0) or 0),
                "+45": int(panel.get("count45", 0) or 0),
                "-45": int(panel.get("countm45", 0) or 0),
            }
        )
        thicknesses.append(_panel_thickness(panel))

    for p in range(panel_count):
        forced_active = 0
        forced_drop = 0
        forced_counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
        for r in range(row_count):
            cell = grid[r][p]
            if cell is None:
                continue
            if cell == DROP_TOKEN:
                forced_drop += 1
                continue
            forced_active += 1
            forced_counts[cell] = forced_counts.get(cell, 0) + 1

        t = thicknesses[p]
        if forced_active > t:
            errors.append(
                _paint_tr(
                    "Panel {panel}: forced active plies {forced_active} exceeds thickness {thickness}."
                ).format(
                    panel=p + 1,
                    forced_active=forced_active,
                    thickness=t,
                )
            )
        remaining_capacity = row_count - forced_drop
        if remaining_capacity < t:
            errors.append(
                _paint_tr(
                    "Panel {panel}: remaining capacity {capacity} is below thickness {thickness}."
                ).format(
                    panel=p + 1,
                    capacity=remaining_capacity,
                    thickness=t,
                )
            )

        for angle in ANGLE_TOKENS:
            target = int(targets[p].get(angle, 0) or 0)
            used = int(forced_counts.get(angle, 0) or 0)
            if used > target:
                errors.append(
                    _paint_tr(
                        "Panel {panel}: forced {angle} count {used} exceeds target {target}."
                    ).format(
                        panel=p + 1,
                        angle=angle,
                        used=used,
                        target=target,
                    )
                )

    if _symmetry_hard_enabled(rules_config) and row_count > 0:
        for r in range(row_count):
            mirror = row_count - 1 - r
            if r > mirror:
                continue
            for p in range(panel_count):
                left = grid[r][p]
                right = grid[mirror][p]
                if left is not None and right is not None and left != right:
                    errors.append(
                        _paint_tr(
                            "Hard symmetry conflict at panel {panel}, rows {row_a}/{row_b}: {left} vs {right}."
                        ).format(
                            panel=p + 1,
                            row_a=r + 1,
                            row_b=mirror + 1,
                            left=left,
                            right=right,
                        )
                    )

    return errors


def grid_to_lock_map(grid: List[List[Optional[str]]]) -> Dict[Tuple[int, int], str]:
    lock_map: Dict[Tuple[int, int], str] = {}
    for r, row in enumerate(grid):
        for p, value in enumerate(row):
            if value is None:
                continue
            lock_map[(r, p)] = str(value)
    return lock_map


def lock_map_to_payload(
    lock_map: Mapping[Tuple[int, int], str],
) -> List[Dict[str, Any]]:
    payload: List[Dict[str, Any]] = []
    for (row, panel), value in sorted(
        lock_map.items(), key=lambda item: (item[0][0], item[0][1])
    ):
        payload.append({"row": int(row), "panel": int(panel), "value": str(value)})
    return payload


def build_paint_state(
    explicit_cells: Any,
    *,
    rows: int,
    panel_count: int,
    panels: Optional[Sequence[Dict[str, Any]]] = None,
    rules_config: Optional[Sequence[Dict[str, Any]]] = None,
) -> PaintState:
    cleaned, errors = sanitize_explicit_cells(
        explicit_cells, rows=rows, panel_count=panel_count
    )
    if errors:
        return PaintState(
            explicit_cells=cleaned,
            derived_grid=[[None for _ in range(panel_count)] for _ in range(rows)],
            lock_map={},
            lock_payload=[],
            errors=list(errors),
        )

    grid, derive_errors = derive_grid_from_explicit(
        cleaned, rows=rows, panel_count=panel_count
    )
    errors.extend(derive_errors)

    if panels and not errors:
        errors.extend(
            _quick_validate(grid=grid, panels=panels, rules_config=rules_config)
        )

    lock_map = grid_to_lock_map(grid)
    payload = lock_map_to_payload(lock_map)
    return PaintState(
        explicit_cells=cleaned,
        derived_grid=grid,
        lock_map=lock_map,
        lock_payload=payload,
        errors=errors,
    )


def apply_edit_to_explicit(
    explicit_cells: Sequence[Dict[str, Any]],
    *,
    row: int,
    panel: int,
    value: Any,
) -> List[Dict[str, Any]]:
    key = (int(row), int(panel))
    dedup: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for entry in explicit_cells:
        try:
            r = int(entry.get("row"))
            p = int(entry.get("panel"))
            token = normalize_tool_value(entry.get("value"))
        except Exception:
            continue
        if token is None:
            continue
        dedup[(r, p)] = {"row": r, "panel": p, "value": token}

    token_new = normalize_tool_value(value)
    if token_new is None:
        dedup.pop(key, None)
    else:
        dedup[key] = {"row": key[0], "panel": key[1], "value": token_new}

    return [
        dedup[item_key]
        for item_key in sorted(dedup.keys(), key=lambda it: (it[0], it[1]))
    ]


__all__ = [
    "ANGLE_TOKENS",
    "DROP_TOKEN",
    "NULL_TOKEN",
    "PAINT_TOOLS",
    "PaintState",
    "apply_edit_to_explicit",
    "build_paint_state",
    "grid_to_lock_map",
    "lock_map_to_payload",
    "normalize_tool_value",
]
