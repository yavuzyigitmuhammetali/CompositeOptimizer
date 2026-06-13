from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from sst.rules.no_near_midplane_drop import protected_full_rows
from sst.scoring.dropoff import drop_quality_metrics
from sst.scoring.scoring import score_sst

from .annotator import render_annotated_sst
from .canonical_profile import CANONICAL_EVALUATION_PROFILE, canonical_parameters
from .localization import localize_report, normalize_report_language
from .types import CellRef, DetailedEvaluationReport, RuleEvaluation, RuleFinding


ANGLE_DEGREES = {
    "0": 0.0,
    "90": 90.0,
    "+45": 45.0,
    "-45": -45.0,
}

ANGLE_VALUES = ("0", "90", "+45", "-45")

CANONICAL_PROFILE: Dict[str, Any] = canonical_parameters()


@dataclass
class _Context:
    grid: List[List[str]]
    panel_names: List[str]
    solver_rule_report: Dict[str, Any]
    rows: int
    panels: int
    active_rows_by_panel: Dict[int, List[int]]
    counts_by_panel: Dict[int, Dict[str, int]]
    thickness_by_panel: Dict[int, int]
    row_mid: float


def _clamp_score(value: float) -> float:
    value_f = float(value)
    if value_f < 0.0:
        return 0.0
    if value_f > 100.0:
        return 100.0
    return round(value_f, 2)


def _score_from_penalty(penalty: float, maximum: float) -> float:
    if maximum <= 0:
        return 100.0
    ratio = float(penalty) / float(maximum)
    return _clamp_score(100.0 * (1.0 - ratio))


def _status_from_score(score: float) -> str:
    if score >= 90:
        return "PASS"
    if score >= 70:
        return "WARN"
    return "FAIL"


def _normalize_grid(grid: Sequence[Sequence[Any]]) -> List[List[str]]:
    if not isinstance(grid, list) or not grid:
        raise ValueError("grid must be a non-empty matrix")
    width = len(grid[0])
    if width <= 0:
        raise ValueError("grid must have at least one panel")
    normalized: List[List[str]] = []
    for r, row in enumerate(grid):
        if not isinstance(row, list) or len(row) != width:
            raise ValueError(f"grid row {r} has inconsistent width")
        out_row: List[str] = []
        for c, cell in enumerate(row):
            val = str(cell)
            if val not in (*ANGLE_VALUES, "DROP"):
                raise ValueError(f"invalid cell value at ({r},{c}): {val}")
            out_row.append(val)
        normalized.append(out_row)
    return normalized


def _normalize_panel_names(
    panel_names: Optional[Sequence[str]], panels: int
) -> List[str]:
    if panel_names is None:
        return [f"P{i + 1}" for i in range(panels)]
    names = [str(name) for name in panel_names]
    if len(names) != panels:
        return [f"P{i + 1}" for i in range(panels)]
    return names


def _active_rows(grid: List[List[str]], panel: int) -> List[int]:
    return [r for r, row in enumerate(grid) if row[panel] != "DROP"]


def _counts(grid: List[List[str]], panel: int) -> Dict[str, int]:
    out = {angle: 0 for angle in ANGLE_VALUES}
    for row in grid:
        val = row[panel]
        if val in out:
            out[val] += 1
    return out


def _build_context(
    *,
    grid: List[List[str]],
    panel_names: List[str],
    solver_rule_report: Optional[Dict[str, Any]],
) -> _Context:
    rows = len(grid)
    panels = len(grid[0])
    active_rows_by_panel = {p: _active_rows(grid, p) for p in range(panels)}
    counts_by_panel = {p: _counts(grid, p) for p in range(panels)}
    thickness_by_panel = {p: len(active_rows_by_panel[p]) for p in range(panels)}
    return _Context(
        grid=grid,
        panel_names=panel_names,
        solver_rule_report=dict(solver_rule_report or {}),
        rows=rows,
        panels=panels,
        active_rows_by_panel=active_rows_by_panel,
        counts_by_panel=counts_by_panel,
        thickness_by_panel=thickness_by_panel,
        row_mid=(rows - 1) / 2.0,
    )


def _solver_reference(
    solver_rule_report: Dict[str, Any],
    keys: Iterable[str],
) -> Tuple[Optional[int], Optional[int]]:
    found = False
    penalty_total = 0
    count_total = 0
    for key in keys:
        entry = solver_rule_report.get(key)
        if not isinstance(entry, dict):
            continue
        found = True
        try:
            penalty_total += int(entry.get("penalty", 0) or 0)
        except Exception:
            pass
        try:
            count_total += int(entry.get("count", 0) or 0)
        except Exception:
            pass
    if not found:
        return None, None
    return penalty_total, count_total


def _mk_eval(
    *,
    rule_id: str,
    display_name: str,
    score: float,
    raw_metrics: Dict[str, Any],
    findings: List[RuleFinding],
    explanation: str,
    solver_rule_report: Dict[str, Any],
    solver_keys: Iterable[str],
) -> RuleEvaluation:
    solver_penalty, solver_count = _solver_reference(solver_rule_report, solver_keys)
    return RuleEvaluation(
        rule_id=rule_id,
        display_name=display_name,
        score_0_100=round(float(score), 2),
        status=_status_from_score(score),
        raw_metrics=raw_metrics,
        findings=findings,
        solver_penalty=solver_penalty,
        solver_count=solver_count,
        explanation=explanation,
    )


def _angle_diff_deg(a: str, b: str) -> float:
    da = ANGLE_DEGREES.get(a)
    db = ANGLE_DEGREES.get(b)
    if da is None or db is None:
        return 0.0
    diff = abs(da - db)
    return min(diff, abs(diff - 180.0), abs(diff + 180.0))


def _adjacent_active_pairs(
    ctx: _Context, panel: int
) -> List[Tuple[int, int, str, str]]:
    rows = ctx.active_rows_by_panel[panel]
    out = []
    for i in range(len(rows) - 1):
        r1 = rows[i]
        r2 = rows[i + 1]
        out.append((r1, r2, ctx.grid[r1][panel], ctx.grid[r2][panel]))
    return out


def _pair_cells(r1: int, r2: int, panel: int) -> List[CellRef]:
    return [CellRef(row=r1, panel=panel), CellRef(row=r2, panel=panel)]


def _eval_symmetry(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    penalty = 0
    max_penalty = 0
    pair_count = 0
    mismatches = 0
    for r in range(ctx.rows):
        mirror = ctx.rows - 1 - r
        if r >= mirror:
            continue
        pair_count += 1
        dist_weight = abs((2 * r) - (ctx.rows - 1)) + 1
        for p in range(ctx.panels):
            max_penalty += dist_weight
            if ctx.grid[r][p] == ctx.grid[mirror][p]:
                continue
            mismatches += 1
            penalty += dist_weight
            severity = "critical" if dist_weight > (ctx.rows / 2.0) else "warning"
            findings.append(
                RuleFinding(
                    rule_id="Symmetry",
                    title="Ayna satir uyumsuzlugu",
                    severity=severity,
                    message=(
                        f"Panel {ctx.panel_names[p]} icin {r + 1}. satir ile "
                        f"{mirror + 1}. satir ayni degil ({ctx.grid[r][p]} != {ctx.grid[mirror][p]})."
                    ),
                    cells=[CellRef(row=r, panel=p), CellRef(row=mirror, panel=p)],
                    panels=[p],
                    metrics={"distance_weight": dist_weight},
                )
            )
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "mirror_pairs": pair_count,
        "cell_mismatches": mismatches,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Ayna satir farklari ve bu farklarin orta eksene uzakligina gore simetri puani hesaplandi."
    return _mk_eval(
        rule_id="Symmetry",
        display_name="Rule 1 - Symmetry",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["Symmetry"],
    )


def _eval_balance(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    penalty = 0
    max_penalty = 0
    panel_diffs: Dict[str, int] = {}
    for p in range(ctx.panels):
        counts = ctx.counts_by_panel[p]
        plus_count = counts["+45"]
        minus_count = counts["-45"]
        diff = abs(plus_count - minus_count)
        panel_diffs[ctx.panel_names[p]] = diff
        t = ctx.thickness_by_panel[p]
        max_penalty += max(1, t * 8)
        if diff == 0:
            continue
        penalty += diff * 6
        dominant = "+45" if plus_count > minus_count else "-45"
        dominant_rows = [
            r for r in ctx.active_rows_by_panel[p] if ctx.grid[r][p] == dominant
        ]
        dominant_rows.sort(
            key=lambda r: abs(r - ctx.row_mid),
            reverse=True,
        )
        for row in dominant_rows[:diff]:
            row_penalty = int(abs(row - ctx.row_mid) + 1)
            penalty += row_penalty * 2
            findings.append(
                RuleFinding(
                    rule_id="Balance",
                    title="Dengesiz +/-45 dagilimi",
                    severity="warning",
                    message=(
                        f"Panel {ctx.panel_names[p]} icin +45/-45 farki {diff}. "
                        f"Dengesiz satir {row + 1} orta eksenden uzakta."
                    ),
                    cells=[CellRef(row=row, panel=p)],
                    panels=[p],
                    metrics={"plus": plus_count, "minus": minus_count, "diff": diff},
                )
            )
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "panel_plus_minus_diff": panel_diffs,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Her panelde +45/-45 sayi farki ve dengesiz ply satirlarinin orta eksene uzakligi dikkate alindi."
    return _mk_eval(
        rule_id="Balance",
        display_name="Rule 2 - Balance",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["Balance"],
    )


def _orientation_group_counts(counts: Dict[str, int]) -> Dict[str, int]:
    return {
        "0": int(counts.get("0", 0)),
        "+/-45": int(counts.get("+45", 0)) + int(counts.get("-45", 0)),
        "90": int(counts.get("90", 0)),
    }


def _eval_orientation_percentage(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    min_pct = float(CANONICAL_PROFILE["orientation"]["min_pct"])
    max_pct = float(CANONICAL_PROFILE["orientation"]["max_pct"])
    penalty = 0
    max_penalty = 0
    per_panel: Dict[str, Any] = {}
    for p in range(ctx.panels):
        t = ctx.thickness_by_panel[p]
        group_counts = _orientation_group_counts(ctx.counts_by_panel[p])
        panel_metrics = {"thickness": t, "groups": {}}
        if t <= 0:
            penalty += 30
            max_penalty += 30
            findings.append(
                RuleFinding(
                    rule_id="OrientationPercentage",
                    title="Panel kalinligi sifir",
                    severity="critical",
                    message=f"Panel {ctx.panel_names[p]} icin aktif ply yok.",
                    panels=[p],
                    metrics={"thickness": t},
                )
            )
            per_panel[ctx.panel_names[p]] = panel_metrics
            continue
        min_count = int((min_pct * t) + 0.999999)
        max_count = int(max_pct * t)
        max_penalty += 3 * t * 10
        for group, count in group_counts.items():
            pct = float(count) / float(t)
            under = max(0, min_count - count)
            over = max(0, count - max_count)
            group_penalty = (under + over) * 10
            penalty += group_penalty
            panel_metrics["groups"][group] = {
                "count": count,
                "pct": round(pct * 100.0, 2),
                "min_count": min_count,
                "max_count": max_count,
                "under": under,
                "over": over,
            }
            if under <= 0 and over <= 0:
                continue
            findings.append(
                RuleFinding(
                    rule_id="OrientationPercentage",
                    title="Oran siniri ihlali",
                    severity="warning",
                    message=(
                        f"Panel {ctx.panel_names[p]} grup {group} orani %{pct * 100.0:.1f}. "
                        f"Beklenen aralik %{min_pct * 100.0:.0f}-%{max_pct * 100.0:.0f}."
                    ),
                    panels=[p],
                    metrics={
                        "group": group,
                        "count": count,
                        "pct": round(pct * 100.0, 2),
                        "under": under,
                        "over": over,
                    },
                )
            )
        per_panel[ctx.panel_names[p]] = panel_metrics
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "min_pct": min_pct,
        "max_pct": max_pct,
        "per_panel": per_panel,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Her panelde 0, +/-45 ve 90 grup yuzdeleri kanonik 8%-67% araligina gore degerlendirildi."
    return _mk_eval(
        rule_id="OrientationPercentage",
        display_name="Rule 3 - Orientation Percentage",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["OrientationPercentage"],
    )


def _eval_external_plies(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    penalty = 0
    max_penalty = max(1, ctx.panels * 50)
    panel_metrics: Dict[str, Any] = {}
    for p in range(ctx.panels):
        rows = ctx.active_rows_by_panel[p]
        top_vals: List[str] = []
        bot_vals: List[str] = []
        if len(rows) >= 2:
            top_vals = [ctx.grid[rows[0]][p], ctx.grid[rows[1]][p]]
            bot_vals = [ctx.grid[rows[-1]][p], ctx.grid[rows[-2]][p]]
        panel_metrics[ctx.panel_names[p]] = {"top": top_vals, "bottom": bot_vals}
        if len(rows) < 2:
            penalty += 25
            findings.append(
                RuleFinding(
                    rule_id="ExternalPlies",
                    title="Yuzeyde yetersiz ply",
                    severity="critical",
                    message=f"Panel {ctx.panel_names[p]} icin ilk iki yuzey ply belirlenemedi.",
                    panels=[p],
                )
            )
            continue
        for side, pair_rows, pair_vals in (
            ("ust", [rows[0], rows[1]], top_vals),
            ("alt", [rows[-1], rows[-2]], bot_vals),
        ):
            first_ok = pair_vals[0] in {"+45", "-45"}
            second_ok = pair_vals[1] in {"+45", "-45"}
            if not first_ok:
                penalty += 12
                findings.append(
                    RuleFinding(
                        rule_id="ExternalPlies",
                        title=f"{side.capitalize()} yuzey ilk ply acisi uygun degil",
                        severity="critical",
                        message=(
                            f"Panel {ctx.panel_names[p]} {side} yuzeyde ilk ply {pair_vals[0]}. "
                            "Beklenen +45 veya -45."
                        ),
                        cells=[CellRef(row=pair_rows[0], panel=p)],
                        panels=[p],
                    )
                )
            if not second_ok:
                penalty += 10
                findings.append(
                    RuleFinding(
                        rule_id="ExternalPlies",
                        title=f"{side.capitalize()} yuzey ikinci ply acisi uygun degil",
                        severity="warning",
                        message=(
                            f"Panel {ctx.panel_names[p]} {side} yuzeyde ikinci ply {pair_vals[1]}. "
                            "Beklenen +45 veya -45."
                        ),
                        cells=[CellRef(row=pair_rows[1], panel=p)],
                        panels=[p],
                    )
                )
            if first_ok and second_ok and pair_vals[0] == pair_vals[1]:
                penalty += 8
                findings.append(
                    RuleFinding(
                        rule_id="ExternalPlies",
                        title=f"{side.capitalize()} yuzeyde +45/-45 ciftlenmesi yok",
                        severity="warning",
                        message=(
                            f"Panel {ctx.panel_names[p]} {side} yuzeyde iki ply da {pair_vals[0]}. "
                            "Birbirini dengeleyen +45/-45 ciftlenmesi beklenir."
                        ),
                        cells=[
                            CellRef(row=pair_rows[0], panel=p),
                            CellRef(row=pair_rows[1], panel=p),
                        ],
                        panels=[p],
                    )
                )
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "per_panel_surface_pairs": panel_metrics,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = (
        "Ilk iki ust ve alt yuzey ply acilari +45/-45 beklentisine gore kontrol edildi."
    )
    return _mk_eval(
        rule_id="ExternalPlies",
        display_name="Rule 4 - External Plies",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["ExternalPlies"],
    )


def _runs_for_panel(ctx: _Context, panel: int) -> List[Tuple[str, List[int]]]:
    rows = ctx.active_rows_by_panel[panel]
    if not rows:
        return []
    runs: List[Tuple[str, List[int]]] = []
    current_angle = ctx.grid[rows[0]][panel]
    current_rows = [rows[0]]
    for row in rows[1:]:
        angle = ctx.grid[row][panel]
        if angle == current_angle:
            current_rows.append(row)
            continue
        runs.append((current_angle, current_rows))
        current_angle = angle
        current_rows = [row]
    runs.append((current_angle, current_rows))
    return runs


def _eval_regular_distribution(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    penalty = 0
    max_penalty = max(1, ctx.panels * 60)
    panel_metrics: Dict[str, Any] = {}
    for p in range(ctx.panels):
        t = ctx.thickness_by_panel[p]
        rows = ctx.active_rows_by_panel[p]
        panel_key = ctx.panel_names[p]
        panel_metrics[panel_key] = {"angles": {}, "max_run": 0}
        if t <= 1:
            continue
        for angle in ANGLE_VALUES:
            positions = [
                i + 1 for i, row in enumerate(rows) if ctx.grid[row][p] == angle
            ]
            k = len(positions)
            if k <= 1:
                panel_metrics[panel_key]["angles"][angle] = {
                    "count": k,
                    "dispersion": 0.0,
                }
                continue
            ideal_spacing = float(t) / float(k + 1)
            deviation = 0.0
            for idx, pos in enumerate(positions, start=1):
                deviation += abs(float(pos) - (idx * ideal_spacing))
            norm_dev = deviation / float(max(1, k * t))
            panel_metrics[panel_key]["angles"][angle] = {
                "count": k,
                "dispersion": round(norm_dev, 4),
            }
            panel_pen = int(round(norm_dev * 20.0))
            penalty += panel_pen
            if norm_dev > 0.35:
                issue_rows = [
                    rows[pos - 1] for pos in positions[: min(3, len(positions))]
                ]
                findings.append(
                    RuleFinding(
                        rule_id="RegularDistribution",
                        title="Ayni aci duzensiz dagilim",
                        severity="warning",
                        message=(
                            f"Panel {panel_key} aci {angle} icin dagilim homojen degil "
                            f"(sapma katsayisi {norm_dev:.3f})."
                        ),
                        cells=[CellRef(row=row, panel=p) for row in issue_rows],
                        panels=[p],
                        metrics={"angle": angle, "dispersion": round(norm_dev, 4)},
                    )
                )
        runs = _runs_for_panel(ctx, p)
        max_run = max((len(run_rows) for _, run_rows in runs), default=0)
        panel_metrics[panel_key]["max_run"] = max_run
        if max_run > 3:
            penalty += (max_run - 3) * 4
            for angle, run_rows in runs:
                if len(run_rows) <= 3:
                    continue
                findings.append(
                    RuleFinding(
                        rule_id="RegularDistribution",
                        title="Lokal kumeleme",
                        severity="warning",
                        message=(
                            f"Panel {panel_key} icin {angle} acisinda {len(run_rows)} ardisik ply var."
                        ),
                        cells=[CellRef(row=row, panel=p) for row in run_rows],
                        panels=[p],
                        metrics={"angle": angle, "run_length": len(run_rows)},
                    )
                )
        max_penalty += max(1, t * 6)
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "per_panel": panel_metrics,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Ayni acilarin kalinlik boyunca homojen dagilimi ve lokal kumelemeler birlikte puanlandi."
    return _mk_eval(
        rule_id="RegularDistribution",
        display_name="Rule 5 - Regular Distribution",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["RegularDistribution"],
    )


def _eval_max_grouping(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    recommended = int(CANONICAL_PROFILE["max_grouping"]["recommended_max"])
    absolute = int(CANONICAL_PROFILE["max_grouping"]["absolute_max"])
    penalty = 0
    max_penalty = 0
    panel_max_runs: Dict[str, int] = {}
    for p in range(ctx.panels):
        t = ctx.thickness_by_panel[p]
        max_penalty += max(1, t * 12)
        panel_max = 0
        for angle, run_rows in _runs_for_panel(ctx, p):
            run_len = len(run_rows)
            panel_max = max(panel_max, run_len)
            if run_len <= recommended:
                continue
            over_rec = run_len - recommended
            penalty += over_rec * 10
            if run_len > absolute:
                penalty += (run_len - absolute) * 15
            findings.append(
                RuleFinding(
                    rule_id="MaxGrouping",
                    title="Maksimum grup limiti asildi",
                    severity="critical" if run_len > absolute else "warning",
                    message=(
                        f"Panel {ctx.panel_names[p]} aci {angle} icin ardisik grup uzunlugu {run_len}. "
                        f"Onerilen limit {recommended}, mutlak limit {absolute}."
                    ),
                    cells=[CellRef(row=row, panel=p) for row in run_rows],
                    panels=[p],
                    metrics={"angle": angle, "run_length": run_len},
                )
            )
        panel_max_runs[ctx.panel_names[p]] = panel_max
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "recommended_max": recommended,
        "absolute_max": absolute,
        "panel_max_run": panel_max_runs,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Ardisik ayni aci gruplari icin onerilen 3 ve mutlak 4 limitlerine gore puanlama yapildi."
    return _mk_eval(
        rule_id="MaxGrouping",
        display_name="Rule 6 - Max Grouping",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["MaxGrouping"],
    )


def _eval_buckling(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    penalty = 0
    max_penalty = 0
    max_mid_distance = max(abs(r - ctx.row_mid) for r in range(ctx.rows))
    pm_count_total = 0
    for p in range(ctx.panels):
        pm_rows = [
            r for r in ctx.active_rows_by_panel[p] if ctx.grid[r][p] in {"+45", "-45"}
        ]
        pm_count_total += len(pm_rows)
        for row in pm_rows:
            mid_distance = abs(row - ctx.row_mid)
            row_penalty = int(max(0.0, max_mid_distance - mid_distance))
            penalty += row_penalty
            max_penalty += int(max_mid_distance)
            if max_mid_distance > 0 and mid_distance / max_mid_distance < 0.55:
                findings.append(
                    RuleFinding(
                        rule_id="BucklingPlacement",
                        title="45 ply orta eksene yakin",
                        severity="warning",
                        message=(
                            f"Panel {ctx.panel_names[p]} satir {row + 1} icin {ctx.grid[row][p]} ply "
                            "buckling acisindan daha dis bolgede konumlanabilir."
                        ),
                        cells=[CellRef(row=row, panel=p)],
                        panels=[p],
                        metrics={"mid_distance": round(mid_distance, 3)},
                    )
                )
    if pm_count_total == 0:
        max_penalty = 1
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "pm45_count": pm_count_total,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Buckling davranisi icin +/-45 ply'lerin orta eksenden uzakta (yuzeylere yakin) olmasi hedeflendi."
    return _mk_eval(
        rule_id="BucklingPlacement",
        display_name="Rule 7 - Buckling Placement",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["BucklingPlacement"],
    )


def _eval_lateral_bending(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    penalty = 0
    max_penalty = 0
    max_mid_distance = max(abs(r - ctx.row_mid) for r in range(ctx.rows))
    ninety_count = 0
    for p in range(ctx.panels):
        ninety_rows = [r for r in ctx.active_rows_by_panel[p] if ctx.grid[r][p] == "90"]
        ninety_count += len(ninety_rows)
        for row in ninety_rows:
            mid_distance = abs(row - ctx.row_mid)
            row_penalty = int(max(0.0, max_mid_distance - mid_distance))
            penalty += row_penalty
            max_penalty += int(max_mid_distance)
            if max_mid_distance > 0 and mid_distance / max_mid_distance < 0.55:
                findings.append(
                    RuleFinding(
                        rule_id="LateralBending",
                        title="90 ply orta eksene yakin",
                        severity="warning",
                        message=(
                            f"Panel {ctx.panel_names[p]} satir {row + 1} icin 90 ply "
                            "lateral bending acisindan daha dis bolgeye alinabilir."
                        ),
                        cells=[CellRef(row=row, panel=p)],
                        panels=[p],
                        metrics={"mid_distance": round(mid_distance, 3)},
                    )
                )
    if ninety_count == 0:
        max_penalty = 1
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "ninety_count": ninety_count,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Lateral bending sertligi icin 90 ply'lerin orta eksenden uzakta (yuzeylere yakin) olmasi hedeflendi."
    return _mk_eval(
        rule_id="LateralBending",
        display_name="Rule 8 - Lateral Bending",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["LateralBending"],
    )


def _eval_coupling(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    penalty = 0
    max_penalty = 0
    bad_count = 0
    good_count = 0
    for p in range(ctx.panels):
        rows = ctx.active_rows_by_panel[p]
        for idx, row in enumerate(rows):
            angle = ctx.grid[row][p]
            if angle not in {"+45", "-45"}:
                continue
            max_penalty += 1
            opposite = "-45" if angle == "+45" else "+45"
            prev_angle = ctx.grid[rows[idx - 1]][p] if idx > 0 else None
            next_angle = ctx.grid[rows[idx + 1]][p] if (idx + 1) < len(rows) else None
            if prev_angle == opposite or next_angle == opposite:
                good_count += 1
                continue
            bad_count += 1
            penalty += 1
            cells = [CellRef(row=row, panel=p)]
            if idx > 0:
                cells.append(CellRef(row=rows[idx - 1], panel=p))
            if idx + 1 < len(rows):
                cells.append(CellRef(row=rows[idx + 1], panel=p))
            findings.append(
                RuleFinding(
                    rule_id="Coupling",
                    title="+/-45 cifti bulunamadi",
                    severity="warning",
                    message=(
                        f"Panel {ctx.panel_names[p]} satir {row + 1} icin {angle} ply "
                        "komsu satirlarda ters aci ile ciftlenmiyor."
                    ),
                    cells=cells,
                    panels=[p],
                )
            )
    score = _score_from_penalty(penalty, max(1, max_penalty))
    raw = {
        "paired_pm45": good_count,
        "unpaired_pm45": bad_count,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max(1, max_penalty),
    }
    explanation = "Coupling etkisini azaltmak icin +/-45 ply'lerin komsu satirlarda ciftlenmesi olculdu."
    return _mk_eval(
        rule_id="Coupling",
        display_name="Grouping - Coupling",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["Coupling"],
    )


def _eval_interlaminar_disorientation(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    penalty = 0
    total_pairs = 0
    shear_bad = 0
    dis_bad = 0
    for p in range(ctx.panels):
        for r1, r2, a, b in _adjacent_active_pairs(ctx, p):
            total_pairs += 1
            if {a, b} == {"0", "90"}:
                shear_bad += 1
                penalty += 4
                findings.append(
                    RuleFinding(
                        rule_id="InterlaminarDisorientation",
                        title="0/90 komsulugu",
                        severity="critical",
                        message=(
                            f"Panel {ctx.panel_names[p]} satir {r1 + 1}-{r2 + 1} icin 0/90 komsulugu var."
                        ),
                        cells=_pair_cells(r1, r2, p),
                        panels=[p],
                        metrics={"pair": [a, b], "delta_deg": 90},
                    )
                )
                continue
            diff = _angle_diff_deg(a, b)
            if diff <= 45.0 + 1e-9:
                continue
            dis_bad += 1
            penalty += 2
            findings.append(
                RuleFinding(
                    rule_id="InterlaminarDisorientation",
                    title="Disorientation limiti asimi",
                    severity="warning",
                    message=(
                        f"Panel {ctx.panel_names[p]} satir {r1 + 1}-{r2 + 1} icin aci farki {diff:.1f} derece."
                    ),
                    cells=_pair_cells(r1, r2, p),
                    panels=[p],
                    metrics={"pair": [a, b], "delta_deg": round(diff, 2)},
                )
            )
    max_penalty = max(1, total_pairs * 4)
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "adjacent_pairs": total_pairs,
        "interlaminar_0_90_count": shear_bad,
        "general_disorientation_count": dis_bad,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Komsu aktif ply ciftlerinde 0/90 keskin gecisleri ve 45 derece ustu aci farklari birlikte olculdu."
    return _mk_eval(
        rule_id="InterlaminarDisorientation",
        display_name="Grouping - Interlaminar & Disorientation",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["InterlaminarShear", "GeneralDisorientation"],
    )


def _drop_events(ctx: _Context) -> List[List[int]]:
    events: List[List[int]] = []
    for b in range(ctx.panels - 1):
        boundary = [0] * ctx.rows
        for r in range(ctx.rows):
            if ctx.grid[r][b] != "DROP" and ctx.grid[r][b + 1] == "DROP":
                boundary[r] = 1
        events.append(boundary)
    return events


def _drop_event_angle(
    ctx: _Context, events: List[List[int]]
) -> List[List[Optional[str]]]:
    out: List[List[Optional[str]]] = []
    for b in range(ctx.panels - 1):
        row_angles: List[Optional[str]] = [None] * ctx.rows
        for r in range(ctx.rows):
            if events[b][r]:
                row_angles[r] = ctx.grid[r][b]
        out.append(row_angles)
    return out


def _eval_dropoff_strategy(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    events = _drop_events(ctx)
    event_angles = _drop_event_angle(ctx, events)
    boundaries = max(0, ctx.panels - 1)
    adjacent_pairs = 0
    uniform_excess = 0
    symmetry_mismatch = 0
    pairing_mismatch = 0
    event_cells: List[CellRef] = []

    for b in range(boundaries):
        drops = events[b]
        for r in range(ctx.rows):
            if not drops[r]:
                continue
            event_cells.append(CellRef(row=r, panel=min(b + 1, ctx.panels - 1)))
            if r + 1 < ctx.rows and drops[r + 1]:
                adjacent_pairs += 1
        if ctx.rows >= 3:
            for start in range(0, ctx.rows - 2):
                count = sum(drops[start : start + 3])
                if count > 1:
                    uniform_excess += count - 1
        for r in range(ctx.rows):
            mirror = ctx.rows - 1 - r
            if r >= mirror:
                continue
            if drops[r] != drops[mirror]:
                symmetry_mismatch += 1
            if drops[r] and drops[mirror]:
                a = event_angles[b][r]
                m = event_angles[b][mirror]
                if a in {"0", "90"}:
                    if a != m:
                        pairing_mismatch += 1
                elif a == "+45":
                    if m != "-45":
                        pairing_mismatch += 1
                elif a == "-45":
                    if m != "+45":
                        pairing_mismatch += 1

    drop_quality = drop_quality_metrics(ctx.grid, surface_guard_rows=2)
    totals = drop_quality.get("totals", {}) if isinstance(drop_quality, dict) else {}
    surface_drop_count = int(totals.get("surface_drop_count", 0) or 0)
    valley_count = int(totals.get("valley_count", 0) or 0)
    valley_depth_total = int(totals.get("valley_depth_total", 0) or 0)

    penalty = 0
    penalty += adjacent_pairs * 8
    penalty += uniform_excess * 6
    penalty += symmetry_mismatch * 6
    penalty += pairing_mismatch * 6
    penalty += surface_drop_count * 4
    if boundaries >= 3 and valley_count == 0:
        penalty += 8

    if adjacent_pairs > 0:
        findings.append(
            RuleFinding(
                rule_id="DropOffStrategy",
                title="Drop paketlenmesi",
                severity="warning",
                message=f"Komsu drop event cift sayisi {adjacent_pairs}.",
                cells=event_cells[: min(12, len(event_cells))],
                metrics={"adjacent_pairs": adjacent_pairs},
            )
        )
    if uniform_excess > 0:
        findings.append(
            RuleFinding(
                rule_id="DropOffStrategy",
                title="Drop dagilimi duzensiz",
                severity="warning",
                message=f"3 satirlik pencerelerde esik asimi {uniform_excess}.",
                cells=event_cells[: min(12, len(event_cells))],
                metrics={"uniform_excess": uniform_excess},
            )
        )
    if symmetry_mismatch > 0:
        findings.append(
            RuleFinding(
                rule_id="DropOffStrategy",
                title="Drop simetri uyumsuzlugu",
                severity="warning",
                message=f"Ayna satir drop mismatch sayisi {symmetry_mismatch}.",
                cells=event_cells[: min(12, len(event_cells))],
                metrics={"symmetry_mismatch": symmetry_mismatch},
            )
        )
    if pairing_mismatch > 0:
        findings.append(
            RuleFinding(
                rule_id="DropOffStrategy",
                title="Drop pairing uyumsuzlugu",
                severity="warning",
                message=f"Ayna satir aci ciftleme mismatch sayisi {pairing_mismatch}.",
                cells=event_cells[: min(12, len(event_cells))],
                metrics={"pairing_mismatch": pairing_mismatch},
            )
        )
    if boundaries >= 3 and valley_count == 0:
        findings.append(
            RuleFinding(
                rule_id="DropOffStrategy",
                title="Sawtooth sinyali zayif",
                severity="info",
                message="Drop sinirlarinda valley davranisi tespit edilmedi.",
                metrics={"valley_count": valley_count},
            )
        )

    max_penalty = max(1, boundaries * max(1, ctx.rows) * 10)
    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "boundaries": boundaries,
        "adjacent_pairs": adjacent_pairs,
        "uniform_excess": uniform_excess,
        "symmetry_mismatch": symmetry_mismatch,
        "pairing_mismatch": pairing_mismatch,
        "surface_drop_count": surface_drop_count,
        "valley_count": valley_count,
        "valley_depth_total": valley_depth_total,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
        "drop_quality": drop_quality,
    }
    explanation = (
        "Drop-off kalite puani; uniform dagilim, paketlenme, simetri/pairing ve valley metrikleri "
        "birlikte degerlendirilerek hesaplandi."
    )
    return _mk_eval(
        rule_id="DropOffStrategy",
        display_name="Drop-Off Strategy & Alt Kurallar",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=[
            "DropOffStrategy",
            "DropOffUniform",
            "DropOffPackage",
            "DropOffSymmetry",
            "DropOffPairing",
        ],
    )


def _eval_surface_drop_protection(ctx: _Context) -> RuleEvaluation:
    findings: List[RuleFinding] = []
    n_surface = int(CANONICAL_PROFILE["surface_drop"]["n_surface"])
    n_core = int(CANONICAL_PROFILE["core_drop"]["n_core"])
    core_rows = set(protected_full_rows(R_full=ctx.rows, n_core=n_core))
    penalty = 0
    max_penalty = 0
    surface_drop_count = 0
    core_drop_count = 0

    for p in range(ctx.panels):
        for r in range(min(n_surface, ctx.rows)):
            for rr in {r, ctx.rows - 1 - r}:
                max_penalty += 12
                if ctx.grid[rr][p] != "DROP":
                    continue
                penalty += 12
                surface_drop_count += 1
                findings.append(
                    RuleFinding(
                        rule_id="SurfaceDropProtection",
                        title="Yuzeyde drop tespit edildi",
                        severity="critical",
                        message=(
                            f"Panel {ctx.panel_names[p]} satir {rr + 1} yuzey bolgesinde DROP."
                        ),
                        cells=[CellRef(row=rr, panel=p)],
                        panels=[p],
                    )
                )
        for r in core_rows:
            max_penalty += 8
            if ctx.grid[r][p] != "DROP":
                continue
            core_drop_count += 1
            penalty += 8
            findings.append(
                RuleFinding(
                    rule_id="SurfaceDropProtection",
                    title="Mid-plane yakininda drop",
                    severity="warning",
                    message=(
                        f"Panel {ctx.panel_names[p]} satir {r + 1} core bolgesinde DROP."
                    ),
                    cells=[CellRef(row=r, panel=p)],
                    panels=[p],
                )
            )
    score = _score_from_penalty(penalty, max(1, max_penalty))
    raw = {
        "n_surface": n_surface,
        "n_core": n_core,
        "surface_drop_count": surface_drop_count,
        "core_drop_count": core_drop_count,
        "core_rows": sorted(core_rows),
        "weighted_penalty": penalty,
        "weighted_penalty_max": max(1, max_penalty),
    }
    explanation = "Yuzey ve mid-plane yakinindaki drop davranisi, no-surface ve no-near-midplane kriterleri ile puanlandi."
    return _mk_eval(
        rule_id="SurfaceDropProtection",
        display_name="Drop Area - Surface/Core Protection",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=["NoSurfaceDrop", "NoNearMidplaneDrop"],
    )


def _matrix_frobenius(matrix: Sequence[Sequence[Any]]) -> float:
    total = 0.0
    for row in matrix:
        for value in row:
            try:
                numeric = float(value)
            except Exception:
                numeric = 0.0
            total += numeric * numeric
    return total**0.5


def _matrix_abs_max(matrix: Sequence[Sequence[Any]]) -> float:
    best = 0.0
    for row in matrix:
        for value in row:
            try:
                numeric = abs(float(value))
            except Exception:
                numeric = 0.0
            if numeric > best:
                best = numeric
    return best


def _ratio_score(value: float, *, warn: float, fail: float) -> float:
    value_f = max(0.0, float(value))
    warn_f = max(1e-9, float(warn))
    fail_f = max(warn_f + 1e-9, float(fail))
    if value_f <= warn_f:
        return 100.0
    if value_f <= fail_f:
        span = fail_f - warn_f
        return _clamp_score(100.0 - (40.0 * ((value_f - warn_f) / span)))
    overflow = (value_f - fail_f) / fail_f
    return _clamp_score(60.0 - (60.0 * overflow))


def _safe_matrix_value(matrix: Sequence[Sequence[Any]], row: int, col: int) -> float:
    try:
        return float(matrix[row][col])
    except Exception:
        return 0.0


def _eval_material_coupling(
    ctx: _Context,
    *,
    materials: Dict[str, Any],
) -> Tuple[Optional[RuleEvaluation], Optional[str], Optional[Dict[str, Any]]]:
    if not isinstance(materials, dict) or not materials:
        return None, None, None
    try:
        from sst.abd import compute_abd_report

        abd_report = compute_abd_report(
            grid=ctx.grid,
            panel_names=ctx.panel_names,
            materials=materials,
        )
    except Exception as exc:
        return None, str(exc), None

    thresholds = dict(CANONICAL_PROFILE.get("material_coupling") or {})
    ext_warn = float(thresholds.get("extensional_warn", 0.05))
    ext_fail = float(thresholds.get("extensional_fail", 0.12))
    mb_warn = float(thresholds.get("membrane_bending_warn", 0.05))
    mb_fail = float(thresholds.get("membrane_bending_fail", 0.12))
    bt_warn = float(thresholds.get("bending_twist_warn", 0.05))
    bt_fail = float(thresholds.get("bending_twist_fail", 0.12))

    findings: List[RuleFinding] = []
    component_scores: List[float] = []
    per_panel: Dict[str, Any] = {}
    raw_panels = (
        abd_report.panel_results if isinstance(abd_report.panel_results, list) else []
    )

    for panel_idx, panel in enumerate(raw_panels):
        if not isinstance(panel, dict):
            continue
        panel_name = str(
            panel.get("panel_name")
            or ctx.panel_names[min(panel_idx, len(ctx.panel_names) - 1)]
        )
        matrix_a = panel.get("A") if isinstance(panel.get("A"), list) else []
        matrix_b = panel.get("B") if isinstance(panel.get("B"), list) else []
        matrix_d = panel.get("D") if isinstance(panel.get("D"), list) else []

        a_ref = max(
            1e-9,
            abs(_safe_matrix_value(matrix_a, 0, 0)),
            abs(_safe_matrix_value(matrix_a, 1, 1)),
            abs(_safe_matrix_value(matrix_a, 2, 2)),
            _matrix_abs_max(matrix_a),
        )
        d_ref = max(
            1e-9,
            abs(_safe_matrix_value(matrix_d, 0, 0)),
            abs(_safe_matrix_value(matrix_d, 1, 1)),
            abs(_safe_matrix_value(matrix_d, 2, 2)),
            _matrix_abs_max(matrix_d),
        )
        b_ref = max(
            1e-9, (_matrix_frobenius(matrix_a) * _matrix_frobenius(matrix_d)) ** 0.5
        )

        ext_ratio = (
            (
                _safe_matrix_value(matrix_a, 0, 2) ** 2
                + _safe_matrix_value(matrix_a, 1, 2) ** 2
            )
            ** 0.5
        ) / a_ref
        bend_ratio = (
            (
                _safe_matrix_value(matrix_d, 0, 2) ** 2
                + _safe_matrix_value(matrix_d, 1, 2) ** 2
            )
            ** 0.5
        ) / d_ref
        mb_ratio = _matrix_frobenius(matrix_b) / b_ref

        ext_score = _ratio_score(ext_ratio, warn=ext_warn, fail=ext_fail)
        mb_score = _ratio_score(mb_ratio, warn=mb_warn, fail=mb_fail)
        bend_score = _ratio_score(bend_ratio, warn=bt_warn, fail=bt_fail)
        component_scores.extend([ext_score, mb_score, bend_score])

        per_panel[panel_name] = {
            "extensional_coupling_ratio": round(ext_ratio, 5),
            "membrane_bending_ratio": round(mb_ratio, 5),
            "bending_twist_ratio": round(bend_ratio, 5),
            "extensional_score": round(ext_score, 2),
            "membrane_bending_score": round(mb_score, 2),
            "bending_twist_score": round(bend_score, 2),
            "A16": round(_safe_matrix_value(matrix_a, 0, 2), 6),
            "A26": round(_safe_matrix_value(matrix_a, 1, 2), 6),
            "D16": round(_safe_matrix_value(matrix_d, 0, 2), 6),
            "D26": round(_safe_matrix_value(matrix_d, 1, 2), 6),
            "B_frobenius": round(_matrix_frobenius(matrix_b), 6),
        }

        if ext_ratio > ext_warn:
            findings.append(
                RuleFinding(
                    rule_id="MaterialCouplingDiagnostics",
                    title="Membran-kesme baglasimi yuksek",
                    severity="critical" if ext_ratio >= ext_fail else "warning",
                    message=(
                        f"{panel_name} icin A16/A26 baglasim orani {ext_ratio:.4f}. "
                        "Balance ve +/-45 ciftlenmesi kontrol edilmeli."
                    ),
                    panels=[panel_idx],
                    metrics={"ratio": round(ext_ratio, 5), "kind": "A16_A26"},
                )
            )
        if mb_ratio > mb_warn:
            findings.append(
                RuleFinding(
                    rule_id="MaterialCouplingDiagnostics",
                    title="Membran-egilme baglasimi yuksek",
                    severity="critical" if mb_ratio >= mb_fail else "warning",
                    message=(
                        f"{panel_name} icin B matrisi baglasim orani {mb_ratio:.4f}. "
                        "Simetri ve drop-blending duzeni tekrar gozden gecirilmeli."
                    ),
                    panels=[panel_idx],
                    metrics={"ratio": round(mb_ratio, 5), "kind": "B"},
                )
            )
        if bend_ratio > bt_warn:
            findings.append(
                RuleFinding(
                    rule_id="MaterialCouplingDiagnostics",
                    title="Egilme-burulma baglasimi yuksek",
                    severity="critical" if bend_ratio >= bt_fail else "warning",
                    message=(
                        f"{panel_name} icin D16/D26 baglasim orani {bend_ratio:.4f}. "
                        "Dis yuzey yerlesimi ve grouping stratejisi gozden gecirilmeli."
                    ),
                    panels=[panel_idx],
                    metrics={"ratio": round(bend_ratio, 5), "kind": "D16_D26"},
                )
            )

    if not component_scores:
        return None, None, None

    score = _clamp_score(sum(component_scores) / float(len(component_scores)))
    raw = {
        "per_panel": per_panel,
        "thresholds": {
            "extensional_warn": ext_warn,
            "extensional_fail": ext_fail,
            "membrane_bending_warn": mb_warn,
            "membrane_bending_fail": mb_fail,
            "bending_twist_warn": bt_warn,
            "bending_twist_fail": bt_fail,
        },
        "warnings": list(getattr(abd_report, "warnings", []) or []),
    }
    explanation = (
        "Malzeme verisi mevcut oldugunda A16/A26, B matrisi ve D16/D26 baglasim gostergeleri "
        "normalize edilerek bagimsiz audit skoruna eklendi."
    )
    evaluation = _mk_eval(
        rule_id="MaterialCouplingDiagnostics",
        display_name="Rule 13 - Material Coupling Diagnostics",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report={},
        solver_keys=[],
    )
    metadata = {
        "units": dict(getattr(abd_report, "units", {}) or {}),
        "warnings": list(getattr(abd_report, "warnings", []) or []),
        "solution_signature": str(getattr(abd_report, "solution_signature", "") or ""),
    }
    return evaluation, None, metadata


def _eval_panel_validation(ctx: _Context) -> Tuple[RuleEvaluation, List[RuleFinding]]:
    findings: List[RuleFinding] = []
    penalty = 0
    max_penalty = 180
    thickness = [ctx.thickness_by_panel[p] for p in range(ctx.panels)]
    panel_order_violations = 0
    monotonic_violations = 0
    row_consistency_violations = 0
    parity_violations = 0
    orient_panel_violations = 0

    for p in range(ctx.panels - 1):
        if thickness[p] >= thickness[p + 1]:
            continue
        panel_order_violations += 1
        penalty += 40
        findings.append(
            RuleFinding(
                rule_id="PanelValidation",
                title="Panel sirasi bozuk",
                severity="critical",
                message=(
                    f"{ctx.panel_names[p]} kalinligi ({thickness[p]}) "
                    f"{ctx.panel_names[p + 1]} kalinligindan ({thickness[p + 1]}) kucuk."
                ),
                panels=[p, p + 1],
            )
        )

    for r in range(ctx.rows):
        for p in range(ctx.panels - 1):
            left_active = ctx.grid[r][p] != "DROP"
            right_active = ctx.grid[r][p + 1] != "DROP"
            if left_active or not right_active:
                continue
            monotonic_violations += 1
            penalty += 10
            findings.append(
                RuleFinding(
                    rule_id="PanelValidation",
                    title="Drop monotonic ihlali",
                    severity="critical",
                    message=(
                        f"Satir {r + 1} icin {ctx.panel_names[p]} DROP iken "
                        f"{ctx.panel_names[p + 1]} aktif."
                    ),
                    cells=[CellRef(row=r, panel=p), CellRef(row=r, panel=p + 1)],
                    panels=[p, p + 1],
                )
            )

    for r in range(ctx.rows):
        active_vals = {
            ctx.grid[r][p] for p in range(ctx.panels) if ctx.grid[r][p] != "DROP"
        }
        if len(active_vals) <= 1:
            continue
        row_consistency_violations += 1
        penalty += 8
        cells = [
            CellRef(row=r, panel=p)
            for p in range(ctx.panels)
            if ctx.grid[r][p] != "DROP"
        ]
        findings.append(
            RuleFinding(
                rule_id="PanelValidation",
                title="Satir aci tutarsizligi",
                severity="warning",
                message=f"Satir {r + 1} icin aktif panellerde birden fazla aci degeri var: {sorted(active_vals)}.",
                cells=cells,
            )
        )

    if ctx.rows % 2 == 0:
        for p in range(ctx.panels):
            if thickness[p] % 2 == 0:
                continue
            parity_violations += 1
            penalty += 8
            findings.append(
                RuleFinding(
                    rule_id="PanelValidation",
                    title="Simetri parite uyumsuzlugu",
                    severity="warning",
                    message=(
                        f"R cift iken {ctx.panel_names[p]} kalinligi tek ({thickness[p]})."
                    ),
                    panels=[p],
                )
            )

    min_pct = float(CANONICAL_PROFILE["orientation"]["min_pct"])
    max_pct = float(CANONICAL_PROFILE["orientation"]["max_pct"])
    for p in range(ctx.panels):
        t = thickness[p]
        if t <= 0:
            continue
        counts = _orientation_group_counts(ctx.counts_by_panel[p])
        for group, count in counts.items():
            pct = float(count) / float(t)
            if min_pct <= pct <= max_pct:
                continue
            orient_panel_violations += 1
            penalty += 5
            findings.append(
                RuleFinding(
                    rule_id="PanelValidation",
                    title="Panel oran validasyon uyarisi",
                    severity="info",
                    message=(
                        f"{ctx.panel_names[p]} icin {group} orani %{pct * 100.0:.1f}, "
                        f"beklenen aralik %{min_pct * 100.0:.0f}-%{max_pct * 100.0:.0f}."
                    ),
                    panels=[p],
                )
            )

    score = _score_from_penalty(penalty, max_penalty)
    raw = {
        "thickness": {ctx.panel_names[p]: thickness[p] for p in range(ctx.panels)},
        "panel_order_violations": panel_order_violations,
        "monotonic_violations": monotonic_violations,
        "row_consistency_violations": row_consistency_violations,
        "parity_violations": parity_violations,
        "orientation_panel_violations": orient_panel_violations,
        "weighted_penalty": penalty,
        "weighted_penalty_max": max_penalty,
    }
    explanation = "Panel order, drop monotonic, satir tutarliligi, parite ve panel oran validasyonlari birlestirilerek puanlandi."
    evaluation = _mk_eval(
        rule_id="PanelValidation",
        display_name="Panel Validations",
        score=score,
        raw_metrics=raw,
        findings=findings,
        explanation=explanation,
        solver_rule_report=ctx.solver_rule_report,
        solver_keys=[],
    )
    return evaluation, findings


def _finding_highlights(findings: List[RuleFinding]) -> List[Dict[str, object]]:
    highlights: List[Dict[str, object]] = []
    label_counter = 1
    for finding in findings:
        if not finding.cells:
            continue
        for cell in finding.cells:
            highlights.append(
                {
                    "row": int(cell.row),
                    "panel": int(cell.panel),
                    "severity": str(finding.severity),
                    "label": str(label_counter),
                }
            )
        label_counter += 1
    return highlights


def _sanitize_rule_id(rule_id: str) -> str:
    return (
        "".join(ch if ch.isalnum() else "_" for ch in str(rule_id)).strip("_").lower()
    )


def _attach_artifacts(
    *,
    report: DetailedEvaluationReport,
    output_dir: Path,
    symmetry_line: bool,
    language: str,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    base_preview = output_dir / "preview_base.png"
    render_annotated_sst(
        panels=report.panel_names,
        grid=report.grid,
        output_path=str(base_preview),
        highlights=[],
        title=None,
        symmetry_line=symmetry_line,
        dpi=190,
    )
    rule_images: Dict[str, str] = {}
    for evaluation in report.rule_evaluations:
        highlights = _finding_highlights(evaluation.findings)
        if not highlights:
            continue
        out_path = output_dir / f"preview_{_sanitize_rule_id(evaluation.rule_id)}.png"
        render_annotated_sst(
            panels=report.panel_names,
            grid=report.grid,
            output_path=str(out_path),
            highlights=highlights,
            title=None,
            symmetry_line=symmetry_line,
            dpi=240,
        )
        rule_images[evaluation.rule_id] = str(out_path)
    report.artifacts["base_preview"] = str(base_preview)
    report.artifacts["rule_images"] = rule_images


def evaluate_sst_detailed(
    *,
    grid: Sequence[Sequence[Any]],
    panel_names: Optional[Sequence[str]] = None,
    solver_rule_report: Optional[Dict[str, Any]] = None,
    materials: Optional[Dict[str, Any]] = None,
    output_dir: Optional[str] = None,
    symmetry_line: bool = True,
    language: str = "tr",
) -> DetailedEvaluationReport:
    report_language = normalize_report_language(language)
    grid_norm = _normalize_grid(grid)
    panels = len(grid_norm[0])
    names = _normalize_panel_names(panel_names, panels)
    ctx = _build_context(
        grid=grid_norm,
        panel_names=names,
        solver_rule_report=solver_rule_report,
    )

    evaluations: List[RuleEvaluation] = []
    evaluations.append(_eval_symmetry(ctx))
    evaluations.append(_eval_balance(ctx))
    evaluations.append(_eval_orientation_percentage(ctx))
    evaluations.append(_eval_external_plies(ctx))
    evaluations.append(_eval_regular_distribution(ctx))
    evaluations.append(_eval_max_grouping(ctx))
    evaluations.append(_eval_buckling(ctx))
    evaluations.append(_eval_lateral_bending(ctx))
    evaluations.append(_eval_coupling(ctx))
    evaluations.append(_eval_interlaminar_disorientation(ctx))
    evaluations.append(_eval_dropoff_strategy(ctx))
    evaluations.append(_eval_surface_drop_protection(ctx))
    material_diag_error: Optional[str] = None
    material_diag_metadata: Optional[Dict[str, Any]] = None
    material_eval, material_diag_error, material_diag_metadata = (
        _eval_material_coupling(
            ctx,
            materials=dict(materials or {}),
        )
    )
    if material_eval is not None:
        evaluations.append(material_eval)
    panel_validation_eval, validations = _eval_panel_validation(ctx)
    evaluations.append(panel_validation_eval)

    scoring = score_sst(
        ctx.grid,
        T=[ctx.thickness_by_panel[p] for p in range(ctx.panels)],
        band_k=None,
        min_pct=CANONICAL_PROFILE["orientation"]["min_pct"],
        max_pct=CANONICAL_PROFILE["orientation"]["max_pct"],
    )
    metadata = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "language": report_language,
        "rows": ctx.rows,
        "panels": ctx.panels,
        "canonical_profile_id": CANONICAL_EVALUATION_PROFILE.get("profile_id"),
        "canonical_profile_source": CANONICAL_EVALUATION_PROFILE.get("source"),
        "canonical_profile": dict(CANONICAL_PROFILE),
        "materials_provided": bool(materials),
    }
    if material_diag_metadata is not None:
        metadata["material_diagnostics"] = dict(material_diag_metadata)
    if material_diag_error:
        metadata["material_diagnostics_error"] = str(material_diag_error)
    notes = [
        "Bu rapor harici degerlendirme motoru ile uretilmistir.",
        "Her kural 0-100 araliginda bagimsiz olarak puanlanir; toplam skor yoktur.",
        "Solver penalty bilgileri sadece referans amaclidir.",
    ]
    if material_diag_metadata is not None:
        notes.append(
            "Malzeme tanimi mevcut oldugu icin CLT/ABD tabanli baglasim tanilari da eklendi."
        )
    elif material_diag_error:
        notes.append(f"Malzeme tabanli audit tanilari atlandi: {material_diag_error}")
    report = DetailedEvaluationReport(
        metadata=metadata,
        grid=ctx.grid,
        panel_names=ctx.panel_names,
        rule_evaluations=evaluations,
        validations=validations,
        notes=notes,
        artifacts={
            "scoring_snapshot": {
                "interlaminar_total_0_90": scoring.total_0_90,
                "coupling_bad": scoring.coupling_bad,
                "regular_distribution_penalty": scoring.reg_penalty,
                "same_angle_penalty": scoring.same_angle_adj_total,
            },
            "material_diagnostics": dict(material_diag_metadata or {}),
        },
    )

    localize_report(report, language=report_language)

    if output_dir:
        _attach_artifacts(
            report=report,
            output_dir=Path(output_dir),
            symmetry_line=bool(symmetry_line),
            language=report_language,
        )
    return report


__all__ = ["CANONICAL_PROFILE", "evaluate_sst_detailed"]
