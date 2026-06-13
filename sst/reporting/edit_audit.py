from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence

from .external_evaluator import evaluate_sst_detailed
from .localization import normalize_report_language
from .types import (
    DetailedEvaluationReport,
    EditAuditDelta,
    RuleDelta,
    RuleEvaluation,
    RuleFinding,
)


def _status_counts(report) -> Dict[str, int]:
    counts = {"PASS": 0, "WARN": 0, "FAIL": 0, "critical_findings": 0}
    for entry in report.rule_evaluations:
        status = str(entry.status).upper()
        counts[status] = counts.get(status, 0) + 1
        counts["critical_findings"] += sum(
            1
            for finding in entry.findings
            if str(finding.severity).lower() == "critical"
        )
    counts["validation_findings"] = len(report.validations)
    return counts


def _all_finding_cells(
    findings: Iterable[RuleFinding], *, rule_id: str
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for finding in findings:
        for cell in finding.cells:
            out.append(
                {
                    "row": int(cell.row),
                    "panel": int(cell.panel),
                    "severity": str(finding.severity),
                    "rule_id": str(rule_id),
                    "title": str(finding.title),
                }
            )
    return out


def _sum_numeric(values: Iterable[Any]) -> float:
    total = 0.0
    for value in values:
        try:
            total += float(value)
        except Exception:
            continue
    return total


def _lang(language: str) -> str:
    return normalize_report_language(language)


def _format_delta(delta: float) -> str:
    return f"{abs(float(delta)):.2f}"


def _rule_reason(
    before: RuleEvaluation, after: RuleEvaluation, *, language: str
) -> str:
    lang = _lang(language)
    before_raw = dict(before.raw_metrics or {})
    after_raw = dict(after.raw_metrics or {})
    rule_id = str(after.rule_id)

    if rule_id == "Symmetry":
        left = int(before_raw.get("cell_mismatches", 0) or 0)
        right = int(after_raw.get("cell_mismatches", 0) or 0)
        if lang == "tr":
            return f"ayna satır uyumsuzluğu {left} -> {right} değişti"
        return f"mirror-row mismatches changed from {left} to {right}"

    if rule_id == "Balance":
        left = int(
            _sum_numeric((before_raw.get("panel_plus_minus_diff") or {}).values())
        )
        right = int(
            _sum_numeric((after_raw.get("panel_plus_minus_diff") or {}).values())
        )
        if lang == "tr":
            return f"+45/-45 dengesizliği toplamı {left} -> {right} oldu"
        return f"total +45/-45 imbalance changed from {left} to {right}"

    if rule_id == "OrientationPercentage":
        left = len(before.findings)
        right = len(after.findings)
        if lang == "tr":
            return f"oran sınırı ihlali bulguları {left} -> {right} oldu"
        return f"ratio-bound findings changed from {left} to {right}"

    if rule_id == "RegularDistribution":
        left = len(before.findings)
        right = len(after.findings)
        if lang == "tr":
            return f"dağılım ve lokal kümelenme bulguları {left} -> {right} oldu"
        return f"distribution and clustering findings changed from {left} to {right}"

    if rule_id == "MaxGrouping":
        left = int(_sum_numeric((before_raw.get("panel_max_run") or {}).values()))
        right = int(_sum_numeric((after_raw.get("panel_max_run") or {}).values()))
        if lang == "tr":
            return f"ardışık grup yükü {left} -> {right} değişti"
        return f"same-angle run burden changed from {left} to {right}"

    if rule_id == "Coupling":
        left = int(before_raw.get("unpaired_pm45", 0) or 0)
        right = int(after_raw.get("unpaired_pm45", 0) or 0)
        if lang == "tr":
            return f"çiftlenmeyen ±45 sayısı {left} -> {right} oldu"
        return f"unpaired ±45 count changed from {left} to {right}"

    if rule_id == "InterlaminarDisorientation":
        left_shear = int(before_raw.get("interlaminar_0_90_count", 0) or 0)
        right_shear = int(after_raw.get("interlaminar_0_90_count", 0) or 0)
        left_dis = int(before_raw.get("general_disorientation_count", 0) or 0)
        right_dis = int(after_raw.get("general_disorientation_count", 0) or 0)
        if lang == "tr":
            return (
                f"0/90 komşuluğu {left_shear} -> {right_shear}, "
                f"disorientation bulguları {left_dis} -> {right_dis}"
            )
        return (
            f"0/90 adjacencies changed from {left_shear} to {right_shear}, "
            f"and disorientation findings from {left_dis} to {right_dis}"
        )

    if rule_id == "DropOffStrategy":
        left_pack = int(before_raw.get("adjacent_pairs", 0) or 0) + int(
            before_raw.get("uniform_excess", 0) or 0
        )
        right_pack = int(after_raw.get("adjacent_pairs", 0) or 0) + int(
            after_raw.get("uniform_excess", 0) or 0
        )
        if lang == "tr":
            return f"drop paketlenme/düzensizlik yükü {left_pack} -> {right_pack} oldu"
        return f"drop packaging/distribution burden changed from {left_pack} to {right_pack}"

    if rule_id == "SurfaceDropProtection":
        left = int(before_raw.get("surface_drop_count", 0) or 0) + int(
            before_raw.get("core_drop_count", 0) or 0
        )
        right = int(after_raw.get("surface_drop_count", 0) or 0) + int(
            after_raw.get("core_drop_count", 0) or 0
        )
        if lang == "tr":
            return f"korumalı bölge drop sayısı {left} -> {right} oldu"
        return f"protected-region drop count changed from {left} to {right}"

    if rule_id == "PanelValidation":
        before_total = _sum_numeric(
            [
                before_raw.get("panel_order_violations", 0),
                before_raw.get("monotonic_violations", 0),
                before_raw.get("row_consistency_violations", 0),
                before_raw.get("parity_violations", 0),
                before_raw.get("orientation_panel_violations", 0),
            ]
        )
        after_total = _sum_numeric(
            [
                after_raw.get("panel_order_violations", 0),
                after_raw.get("monotonic_violations", 0),
                after_raw.get("row_consistency_violations", 0),
                after_raw.get("parity_violations", 0),
                after_raw.get("orientation_panel_violations", 0),
            ]
        )
        if lang == "tr":
            return (
                f"panel validasyon yükü {int(before_total)} -> {int(after_total)} oldu"
            )
        return f"panel-validation burden changed from {int(before_total)} to {int(after_total)}"

    if rule_id == "MaterialCouplingDiagnostics":
        before_panels = before_raw.get("per_panel") or {}
        after_panels = after_raw.get("per_panel") or {}

        def _max_ratio(panels: Dict[str, Any], key: str) -> float:
            return max(
                [
                    float(metrics.get(key, 0.0) or 0.0)
                    for metrics in panels.values()
                    if isinstance(metrics, dict)
                ]
                + [0.0]
            )

        ext_left = _max_ratio(before_panels, "extensional_coupling_ratio")
        ext_right = _max_ratio(after_panels, "extensional_coupling_ratio")
        mb_left = _max_ratio(before_panels, "membrane_bending_ratio")
        mb_right = _max_ratio(after_panels, "membrane_bending_ratio")
        bend_left = _max_ratio(before_panels, "bending_twist_ratio")
        bend_right = _max_ratio(after_panels, "bending_twist_ratio")
        if lang == "tr":
            return (
                f"A16/A26 {ext_left:.4f} -> {ext_right:.4f}, "
                f"B {mb_left:.4f} -> {mb_right:.4f}, "
                f"D16/D26 {bend_left:.4f} -> {bend_right:.4f} oldu"
            )
        return (
            f"A16/A26 changed from {ext_left:.4f} to {ext_right:.4f}, "
            f"B from {mb_left:.4f} to {mb_right:.4f}, "
            f"and D16/D26 from {bend_left:.4f} to {bend_right:.4f}"
        )

    left = len(before.findings)
    right = len(after.findings)
    if lang == "tr":
        return f"bulgu sayısı {left} -> {right} oldu"
    return f"finding count changed from {left} to {right}"


def _rule_delta_summary(
    before: RuleEvaluation, after: RuleEvaluation, *, language: str
) -> str:
    delta = float(after.score_0_100) - float(before.score_0_100)
    reason = _rule_reason(before, after, language=language)
    lang = _lang(language)
    if delta > 0.01:
        if lang == "tr":
            return (
                f"{after.display_name} {_format_delta(delta)} puan iyileşti; {reason}."
            )
        return f"{after.display_name} improved by {_format_delta(delta)} points because {reason}."
    if delta < -0.01:
        if lang == "tr":
            return (
                f"{after.display_name} {_format_delta(delta)} puan kötüleşti; {reason}."
            )
        return f"{after.display_name} worsened by {_format_delta(delta)} points because {reason}."
    if lang == "tr":
        return f"{after.display_name} sabit kaldı; {reason}."
    return f"{after.display_name} stayed flat; {reason}."


def evaluate_sst_edit_delta(
    *,
    baseline_grid: Sequence[Sequence[Any]],
    current_grid: Sequence[Sequence[Any]],
    panel_names: Optional[Sequence[str]] = None,
    materials: Optional[Dict[str, Any]] = None,
    language: str = "tr",
    baseline_report: Optional[DetailedEvaluationReport] = None,
) -> EditAuditDelta:
    baseline = baseline_report
    if baseline is None:
        baseline = evaluate_sst_detailed(
            grid=baseline_grid,
            panel_names=panel_names,
            materials=materials,
            language=language,
        )
    current_report = evaluate_sst_detailed(
        grid=current_grid,
        panel_names=panel_names,
        materials=materials,
        language=language,
    )

    before_by_rule = {str(entry.rule_id): entry for entry in baseline.rule_evaluations}
    rule_deltas: List[RuleDelta] = []
    for current in current_report.rule_evaluations:
        previous = before_by_rule.get(str(current.rule_id))
        if previous is None:
            continue
        delta_score = round(float(current.score_0_100) - float(previous.score_0_100), 2)
        trend = "stable"
        if delta_score > 0.01:
            trend = "improved"
        elif delta_score < -0.01:
            trend = "worsened"
        rule_deltas.append(
            RuleDelta(
                rule_id=str(current.rule_id),
                display_name=str(current.display_name),
                before_score_0_100=float(previous.score_0_100),
                after_score_0_100=float(current.score_0_100),
                delta_score_0_100=float(delta_score),
                before_status=str(previous.status),
                after_status=str(current.status),
                before_finding_count=len(previous.findings),
                after_finding_count=len(current.findings),
                trend=trend,
                summary=_rule_delta_summary(previous, current, language=language),
            )
        )

    rule_deltas.sort(
        key=lambda item: (
            abs(float(item.delta_score_0_100)),
            float(item.after_score_0_100),
        ),
        reverse=True,
    )

    changed = [entry.summary for entry in rule_deltas if str(entry.trend) != "stable"]
    if not changed:
        if _lang(language) == "tr":
            changed = [
                "Yapılan değişiklik audit skorlarını korudu; anlamlı bir artış veya azalış yok."
            ]
        else:
            changed = [
                "The latest edit preserved audit quality; no material score increase or decrease was detected."
            ]

    summary_counts = {
        "baseline": _status_counts(baseline),
        "current": _status_counts(current_report),
        "improved_rules": sum(
            1 for item in rule_deltas if str(item.trend) == "improved"
        ),
        "worsened_rules": sum(
            1 for item in rule_deltas if str(item.trend) == "worsened"
        ),
        "changed_rules": sum(1 for item in rule_deltas if str(item.trend) != "stable"),
    }

    highlight_cells: List[Dict[str, Any]] = []
    for evaluation in current_report.rule_evaluations:
        highlight_cells.extend(
            _all_finding_cells(evaluation.findings, rule_id=str(evaluation.rule_id))
        )
    highlight_cells.extend(
        _all_finding_cells(current_report.validations, rule_id="Validation")
    )

    return EditAuditDelta(
        baseline_report=baseline,
        current_report=current_report,
        summary_counts=summary_counts,
        rule_deltas=rule_deltas,
        change_notes=changed,
        highlight_cells=highlight_cells,
    )


__all__ = ["evaluate_sst_edit_delta"]
