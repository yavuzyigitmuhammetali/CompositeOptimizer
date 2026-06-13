from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Any, Dict, Iterable, List, Optional, Tuple


DEFAULT_MIN_PCT = Decimal("0.08")
DEFAULT_MAX_PCT = Decimal("0.67")
SPECIAL_MAX_PCT = Decimal("0.80")
_SCALE = Decimal("10000")
_SCALE_INT = 10000


@dataclass(frozen=True)
class OrientationPctBounds:
    min_pct: Optional[Decimal]
    max_pct: Optional[Decimal]
    max80_enabled: bool

    def min_display(self) -> Optional[int]:
        if self.min_pct is None:
            return None
        return int((self.min_pct * 100).to_integral_value(rounding=ROUND_HALF_UP))

    def max_display(self) -> Optional[int]:
        if self.max_pct is None:
            return None
        return int((self.max_pct * 100).to_integral_value(rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class OrientationPctPanelResult:
    panel_index: int
    panel_name: str
    total: int
    group_counts: Dict[str, int]
    group_pcts: Dict[str, Optional[Decimal]]
    group_status: Dict[str, str]
    ok: bool
    defined: bool


def _coerce_pct_value(value: Any, *, name: str) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a number, not bool")
    try:
        raw = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number") from exc
    if raw < 0:
        raise ValueError(f"{name} must be >= 0")
    if raw > 1.0:
        return raw / 100.0
    return raw


def _to_decimal_pct(value: Optional[float]) -> Optional[Decimal]:
    if value is None:
        return None
    return Decimal(str(value))


def normalize_orientation_pct_params(
    params: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    params = dict(params or {})
    allow_special = bool(
        params.get("allow_special_max80")
        or params.get("allow_max80")
        or params.get("allow_max_80")
    )
    params["allow_special_max80"] = allow_special
    min_raw = params.get("min_pct", float(DEFAULT_MIN_PCT))
    if "max_pct" in params:
        max_raw = params.get("max_pct")
    else:
        max_raw = float(SPECIAL_MAX_PCT if allow_special else DEFAULT_MAX_PCT)
    min_pct = _coerce_pct_value(min_raw, name="min_pct")
    max_pct = _coerce_pct_value(max_raw, name="max_pct")
    params["min_pct"] = min_pct
    params["max_pct"] = max_pct
    return params


def get_orientation_pct_bounds(
    params: Optional[Dict[str, Any]],
) -> OrientationPctBounds:
    normalized = normalize_orientation_pct_params(params)
    min_pct = _to_decimal_pct(normalized.get("min_pct"))
    max_pct = _to_decimal_pct(normalized.get("max_pct"))
    max80_enabled = bool(normalized.get("allow_special_max80", False)) and (
        max_pct is not None and max_pct >= SPECIAL_MAX_PCT
    )
    return OrientationPctBounds(
        min_pct=min_pct, max_pct=max_pct, max80_enabled=max80_enabled
    )


def _scaled_bound(pct: Optional[Decimal], *, rounding) -> Optional[int]:
    if pct is None:
        return None
    return int((pct * _SCALE).to_integral_value(rounding=rounding))


def evaluate_orientation_percentage_panels(
    panels: Iterable[Dict[str, Any]],
    params: Optional[Dict[str, Any]],
) -> Tuple[OrientationPctBounds, List[OrientationPctPanelResult]]:
    bounds = get_orientation_pct_bounds(params)
    results: List[OrientationPctPanelResult] = []
    min_scaled = _scaled_bound(bounds.min_pct, rounding=ROUND_CEILING)
    max_scaled = _scaled_bound(bounds.max_pct, rounding=ROUND_FLOOR)

    for idx, panel in enumerate(panels):
        name = str(panel.get("name") or f"P{idx + 1}")
        count0 = int(panel.get("count0", 0))
        count90 = int(panel.get("count90", 0))
        count45 = int(panel.get("count45", 0))
        countm45 = int(panel.get("countm45", 0))
        total = count0 + count90 + count45 + countm45
        group_counts = {
            "0": count0,
            "+/-45": count45 + countm45,
            "90": count90,
        }
        defined = total > 0
        group_pcts: Dict[str, Optional[Decimal]] = {}
        group_status: Dict[str, str] = {}
        ok = True
        for key, count in group_counts.items():
            if not defined:
                group_pcts[key] = None
                group_status[key] = "NA"
                ok = False
                continue
            pct = Decimal(count) / Decimal(total)
            group_pcts[key] = pct
            status = "OK"
            if min_scaled is not None:
                if count * _SCALE_INT < min_scaled * total:
                    status = "LOW"
            if max_scaled is not None:
                if count * _SCALE_INT > max_scaled * total:
                    status = "HIGH"
            if status != "OK":
                ok = False
            group_status[key] = status

        results.append(
            OrientationPctPanelResult(
                panel_index=idx,
                panel_name=name,
                total=total,
                group_counts=group_counts,
                group_pcts=group_pcts,
                group_status=group_status,
                ok=ok,
                defined=defined,
            )
        )

    return bounds, results


def format_orientation_percentage_message(
    result: OrientationPctPanelResult,
    bounds: OrientationPctBounds,
) -> str:
    panel_label = f"Panel {result.panel_index + 1} ({result.panel_name})"
    if not result.defined:
        return f"{panel_label}: orientation percentages undefined. Total=0."

    min_display = bounds.min_display()
    max_display = bounds.max_display()
    lines = [
        f"{panel_label}: orientation percentages out of range. Total={result.total}."
    ]
    for key in ("0", "+/-45", "90"):
        count = result.group_counts[key]
        pct = result.group_pcts[key] or Decimal("0")
        pct_display = (pct * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        status = result.group_status.get(key, "OK")
        if status == "OK":
            status_text = "OK"
        elif status == "LOW":
            status_text = f"< {min_display}%"
        elif status == "HIGH":
            status_text = f"> {max_display}%"
        else:
            status_text = "N/A"
        lines.append(f"{key}: {count} ({pct_display:.1f}%) {status_text}")

    if min_display is not None and max_display is not None:
        lines.append(
            f"Active bounds: [{min_display}%, {max_display}%] "
            f"(max80 {'enabled' if bounds.max80_enabled else 'disabled'})"
        )
    return "\n".join(lines)


__all__ = [
    "DEFAULT_MIN_PCT",
    "DEFAULT_MAX_PCT",
    "SPECIAL_MAX_PCT",
    "OrientationPctBounds",
    "OrientationPctPanelResult",
    "evaluate_orientation_percentage_panels",
    "format_orientation_percentage_message",
    "get_orientation_pct_bounds",
    "normalize_orientation_pct_params",
]
