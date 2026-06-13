from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

import matplotlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepInFrame,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .localization import localize_report, normalize_report_language, report_ui_text
from .rule_guidance import build_rule_recommendations, get_rule_guidance
from .types import DetailedEvaluationReport, RuleEvaluation, RuleFinding


PDF_FONT_REGULAR = "SSTDejaVuSans"
PDF_FONT_BOLD = "SSTDejaVuSans-Bold"


def _ensure_report_fonts() -> None:
    registered = set(pdfmetrics.getRegisteredFontNames())
    if PDF_FONT_REGULAR in registered and PDF_FONT_BOLD in registered:
        return
    font_root = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    regular_path = font_root / "DejaVuSans.ttf"
    bold_path = font_root / "DejaVuSans-Bold.ttf"
    if PDF_FONT_REGULAR not in registered:
        pdfmetrics.registerFont(TTFont(PDF_FONT_REGULAR, str(regular_path)))
    if PDF_FONT_BOLD not in registered:
        pdfmetrics.registerFont(TTFont(PDF_FONT_BOLD, str(bold_path)))


def _status_color(status: str):
    text = str(status).upper()
    if text == "PASS":
        return colors.HexColor("#2A9D8F")
    if text == "WARN":
        return colors.HexColor("#F4A261")
    return colors.HexColor("#E76F51")


def _format_score(value: float) -> str:
    return f"{float(value):.2f}"


def _fit_image_to_box(image: Image, *, max_width: float, max_height: float) -> None:
    raw_w = float(
        getattr(image, "imageWidth", 0) or getattr(image, "drawWidth", 0) or 0
    )
    raw_h = float(
        getattr(image, "imageHeight", 0) or getattr(image, "drawHeight", 0) or 0
    )
    if raw_w <= 0 or raw_h <= 0:
        image._restrictSize(max_width, max_height)
        return
    scale = min(max_width / raw_w, max_height / raw_h)
    if scale <= 0:
        return
    image.drawWidth = raw_w * scale
    image.drawHeight = raw_h * scale


def _flatten_metrics(data: Dict[str, Any], prefix: str = "") -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    for key in sorted(data.keys(), key=lambda item: str(item).lower()):
        value = data.get(key)
        label = f"{prefix}{key}" if not prefix else f"{prefix}.{key}"
        if isinstance(value, dict):
            out.extend(_flatten_metrics(value, prefix=label))
            continue
        if isinstance(value, list):
            if value and all(not isinstance(item, (dict, list)) for item in value):
                out.append((label, ", ".join(str(item) for item in value)))
            continue
        out.append((label, str(value)))
    return out


def _metrics_table(
    metrics: Dict[str, Any], *, language: str, max_rows: int = 14
) -> Table:
    rows = [
        [
            report_ui_text("report.metrics.metric", language=language),
            report_ui_text("report.metrics.value", language=language),
        ]
    ]
    flat = _flatten_metrics(metrics)
    for key, value in flat[:max_rows]:
        rows.append([key, value])
    table = Table(rows, colWidths=[62 * mm, 105 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1D3557")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), PDF_FONT_BOLD),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#8D99AE")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8F9FA")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def _score_card(evaluation: RuleEvaluation, *, language: str) -> Table:
    score = _format_score(evaluation.score_0_100)
    status = str(evaluation.status)
    solver_text = "-"
    if evaluation.solver_penalty is not None or evaluation.solver_count is not None:
        solver_text = report_ui_text(
            "report.solver.ref.value",
            language=language,
            penalty=evaluation.solver_penalty
            if evaluation.solver_penalty is not None
            else "-",
            count=evaluation.solver_count
            if evaluation.solver_count is not None
            else "-",
        )
    rows = [
        [
            report_ui_text("report.scorecard.rule", language=language),
            evaluation.display_name,
        ],
        [report_ui_text("report.scorecard.score", language=language), score],
        [report_ui_text("report.scorecard.status", language=language), status],
        [report_ui_text("report.scorecard.solver_ref", language=language), solver_text],
    ]
    table = Table(rows, colWidths=[35 * mm, 132 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#ADB5BD")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F3F5")),
                ("FONTNAME", (0, 0), (0, -1), PDF_FONT_BOLD),
                ("FONTNAME", (1, 0), (1, -1), PDF_FONT_REGULAR),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (1, 2), (1, 2), _status_color(status)),
                ("FONTNAME", (1, 1), (1, 1), PDF_FONT_BOLD),
            ]
        )
    )
    return table


def _score_overview_table(evaluations: List[RuleEvaluation], *, language: str) -> Table:
    rows: List[List[str]] = [
        [
            report_ui_text("report.summary.rule", language=language),
            report_ui_text("report.summary.score", language=language),
            report_ui_text("report.summary.status", language=language),
            report_ui_text("report.summary.findings", language=language),
        ]
    ]
    for evaluation in evaluations:
        rows.append(
            [
                str(evaluation.display_name),
                _format_score(evaluation.score_0_100),
                str(evaluation.status),
                str(len(evaluation.findings)),
            ]
        )
    table = Table(rows, colWidths=[96 * mm, 22 * mm, 24 * mm, 25 * mm], repeatRows=1)
    style = TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003049")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), PDF_FONT_BOLD),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#6C757D")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )
    for row_idx, evaluation in enumerate(evaluations, start=1):
        style.add(
            "TEXTCOLOR",
            (1, row_idx),
            (1, row_idx),
            _status_color(str(evaluation.status)),
        )
    table.setStyle(style)
    return table


def _solver_reference_table(
    evaluations: Iterable[RuleEvaluation], *, language: str
) -> Table:
    rows = [
        [
            report_ui_text("report.solver.table_rule", language=language),
            report_ui_text("report.solver.table_penalty", language=language),
            report_ui_text("report.solver.table_count", language=language),
        ]
    ]
    for evaluation in evaluations:
        if evaluation.solver_penalty is None and evaluation.solver_count is None:
            continue
        rows.append(
            [
                str(evaluation.rule_id),
                str(
                    evaluation.solver_penalty
                    if evaluation.solver_penalty is not None
                    else "-"
                ),
                str(
                    evaluation.solver_count
                    if evaluation.solver_count is not None
                    else "-"
                ),
            ]
        )
    if len(rows) == 1:
        rows.append(["-", "-", "-"])
    table = Table(rows, colWidths=[95 * mm, 34 * mm, 34 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1D3557")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), PDF_FONT_BOLD),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#ADB5BD")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def _validation_table(validations: List[RuleFinding], *, language: str) -> Table:
    rows = [
        [
            report_ui_text("report.validations.table_severity", language=language),
            report_ui_text("report.validations.table_title", language=language),
            report_ui_text("report.validations.table_message", language=language),
        ]
    ]
    for finding in validations[:40]:
        message = str(finding.message)
        if len(message) > 120:
            message = message[:117] + "..."
        rows.append([str(finding.severity).upper(), str(finding.title), message])
    if len(rows) == 1:
        rows.append(["-", "-", "-"])
    table = Table(rows, colWidths=[24 * mm, 50 * mm, 89 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003049")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), PDF_FONT_BOLD),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#6C757D")),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def _append_preview_if_exists(
    story: List[Any],
    *,
    image_path: str,
    width_mm: float,
    max_height_mm: float,
    title: str,
    styles,
) -> None:
    path = Path(image_path)
    if not path.exists():
        return
    if str(title).strip():
        story.append(Paragraph(title, styles["Heading3"]))
    img = Image(str(path))
    _fit_image_to_box(img, max_width=width_mm * mm, max_height=max_height_mm * mm)
    img.hAlign = "CENTER"
    story.append(img)
    story.append(Spacer(1, 4 * mm))


def _finding_budget_for_analysis(*, evaluation: RuleEvaluation) -> int:
    budget = 12
    if evaluation.raw_metrics:
        metric_count = len(_flatten_metrics(evaluation.raw_metrics))
        if metric_count > 20:
            budget -= 4
        elif metric_count > 14:
            budget -= 3
        elif metric_count > 10:
            budget -= 2
        elif metric_count > 6:
            budget -= 1
    if evaluation.findings:
        avg_len = sum(len(str(item.message)) for item in evaluation.findings) / float(
            len(evaluation.findings)
        )
        if avg_len > 180:
            budget -= 5
        elif avg_len > 130:
            budget -= 4
        elif avg_len > 90:
            budget -= 2
    return max(4, int(budget))


def _rule_analysis_page_flowable(
    *,
    idx: int,
    evaluation: RuleEvaluation,
    language: str,
    styles,
    page_width: float,
    page_height: float,
) -> KeepInFrame:
    guidance = get_rule_guidance(evaluation.rule_id, language=language)
    recommendations = build_rule_recommendations(evaluation, language=language)
    metrics_flat = _flatten_metrics(evaluation.raw_metrics)
    findings_limit = _finding_budget_for_analysis(evaluation=evaluation)
    metrics_max_rows = 18
    if len(metrics_flat) > 20:
        metrics_max_rows = 12
    elif len(metrics_flat) > 14:
        metrics_max_rows = 14
    elif len(metrics_flat) > 10:
        metrics_max_rows = 16

    items: List[Any] = []
    items.append(
        Paragraph(
            f"{idx}. {evaluation.display_name} - {report_ui_text('report.rule.analysis_page', language=language)}",
            styles["CardTitle"],
        )
    )
    items.append(Spacer(1, 2 * mm))
    items.append(
        Paragraph(
            f"{report_ui_text('report.rule.definition', language=language)}: {guidance.get('definition', '-')}",
            styles["BodySmall"],
        )
    )
    items.append(Spacer(1, 1.5 * mm))
    items.append(
        Paragraph(
            f"{report_ui_text('report.rule.expectation', language=language)}: {guidance.get('expectation', '-')}",
            styles["BodySmall"],
        )
    )
    items.append(Spacer(1, 2 * mm))
    items.append(_score_card(evaluation, language=language))
    items.append(Spacer(1, 2 * mm))
    if evaluation.explanation:
        items.append(
            Paragraph(
                f"{report_ui_text('report.rule.violation_logic', language=language)}: {evaluation.explanation}",
                styles["BodySmall"],
            )
        )
        items.append(Spacer(1, 2 * mm))
    items.append(
        _metrics_table(
            evaluation.raw_metrics,
            language=language,
            max_rows=metrics_max_rows,
        )
    )
    items.append(Spacer(1, 2 * mm))

    if evaluation.findings:
        items.append(
            Paragraph(
                report_ui_text("report.rule.findings", language=language),
                styles["Heading4"],
            )
        )
        for finding in evaluation.findings[:findings_limit]:
            line = f"- [{str(finding.severity).upper()}] {finding.title}: {finding.message}"
            items.append(Paragraph(line, styles["BodySmall"]))
        remaining = len(evaluation.findings) - findings_limit
        if remaining > 0:
            items.append(
                Paragraph(
                    f"- {report_ui_text('report.rule.more_findings', language=language, count=remaining)}",
                    styles["BodySmall"],
                )
            )
    else:
        items.append(
            Paragraph(
                f"{report_ui_text('report.rule.findings', language=language)}: {report_ui_text('report.rule.findings_none', language=language)}",
                styles["BodySmall"],
            )
        )
    items.append(Spacer(1, 2 * mm))
    items.append(
        Paragraph(
            report_ui_text("report.rule.recommendations", language=language),
            styles["Heading4"],
        )
    )
    if recommendations:
        for rec in recommendations[:6]:
            items.append(Paragraph(f"- {rec}", styles["BodySmall"]))
    else:
        items.append(
            Paragraph(
                report_ui_text(
                    "report.rule.no_recommendation_needed", language=language
                ),
                styles["BodySmall"],
            )
        )

    return KeepInFrame(
        maxWidth=page_width,
        maxHeight=page_height,
        content=items,
        mode="shrink",
    )


def _rule_visual_page_flowable(
    *,
    idx: int,
    evaluation: RuleEvaluation,
    language: str,
    styles,
    page_width: float,
    page_height: float,
    image_path: str,
) -> List[Any]:
    items: List[Any] = []
    items.append(
        Paragraph(
            f"{idx}. {evaluation.display_name} - {report_ui_text('report.rule.visual_page', language=language)}",
            styles["CardTitle"],
        )
    )
    items.append(Spacer(1, 2 * mm))
    items.append(
        Paragraph(
            f"{report_ui_text('report.rule.annotated', language=language)} | "
            f"{report_ui_text('report.rule.finding_total', language=language, count=len(evaluation.findings))}",
            styles["BodySmall"],
        )
    )
    items.append(Spacer(1, 3 * mm))
    if image_path and Path(image_path).exists():
        image = Image(str(image_path))
        image.hAlign = "CENTER"
        _fit_image_to_box(
            image,
            max_width=page_width,
            max_height=max(120 * mm, page_height - (24 * mm)),
        )
        items.append(image)
    else:
        items.append(
            Paragraph(
                report_ui_text("report.rule.no_preview", language=language),
                styles["BodySmall"],
            )
        )
    return items


def _draw_page_chrome(canvas, doc, *, language: str) -> None:
    width, height = A4
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#DEE2E6"))
    canvas.setLineWidth(0.6)
    canvas.line(
        doc.leftMargin, height - 12 * mm, width - doc.rightMargin, height - 12 * mm
    )

    canvas.setFont(PDF_FONT_REGULAR, 8)
    canvas.setFillColor(colors.HexColor("#495057"))
    canvas.drawString(
        doc.leftMargin, 8 * mm, report_ui_text("report.footer", language=language)
    )
    canvas.drawRightString(width - doc.rightMargin, 8 * mm, str(canvas.getPageNumber()))
    canvas.restoreState()


def build_detailed_pdf_report(
    *,
    report: DetailedEvaluationReport,
    output_path: str,
    title: str | None = None,
    language: str | None = None,
) -> str:
    lang = normalize_report_language(
        language or str(report.metadata.get("language", "tr"))
    )
    localize_report(report, language=lang)

    report_title = str(title or report_ui_text("report.title", language=lang))
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=16 * mm,
        bottomMargin=14 * mm,
        title=report_title,
    )

    _ensure_report_fonts()
    styles = getSampleStyleSheet()
    for style_name in ("Normal", "BodyText", "BodySmall"):
        if style_name in styles:
            styles[style_name].fontName = PDF_FONT_REGULAR
    for style_name in ("Title", "Heading1", "Heading2", "Heading3", "Heading4"):
        if style_name in styles:
            styles[style_name].fontName = PDF_FONT_BOLD
    styles.add(
        ParagraphStyle(
            name="BodySmall",
            parent=styles["BodyText"],
            fontName=PDF_FONT_REGULAR,
            fontSize=9,
            leading=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CardTitle",
            parent=styles["Heading2"],
            fontName=PDF_FONT_BOLD,
            fontSize=12,
            textColor=colors.HexColor("#1D3557"),
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverTitle",
            parent=styles["Title"],
            fontName=PDF_FONT_BOLD,
            fontSize=22,
            leading=26,
            textColor=colors.white,
        )
    )

    story: List[Any] = []

    cover_card = Table(
        [
            [Paragraph(report_title, styles["CoverTitle"])],
            [
                Paragraph(
                    report_ui_text("report.cover.subtitle", language=lang),
                    styles["BodySmall"],
                )
            ],
        ],
        colWidths=[175 * mm],
    )
    cover_card.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1D3557")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(cover_card)
    story.append(Spacer(1, 4 * mm))

    generated_at = report.metadata.get("generated_at_utc", "-")
    meta_lines = [
        report_ui_text("report.cover.generated_at", language=lang, value=generated_at),
        report_ui_text(
            "report.cover.grid",
            language=lang,
            rows=report.metadata.get("rows", "-"),
            panels=report.metadata.get("panels", "-"),
        ),
        report_ui_text(
            "report.cover.profile",
            language=lang,
            profile_id=report.metadata.get("canonical_profile_id", "-"),
        ),
    ]
    for line in meta_lines:
        story.append(Paragraph(line, styles["BodySmall"]))

    if report.notes:
        story.append(Spacer(1, 2 * mm))
        story.append(
            Paragraph(
                report_ui_text("report.cover.notes", language=lang), styles["Heading3"]
            )
        )
        for note in report.notes:
            story.append(Paragraph(f"- {note}", styles["BodySmall"]))

    story.append(Spacer(1, 4 * mm))
    story.append(
        HRFlowable(width="100%", color=colors.HexColor("#CED4DA"), thickness=0.8)
    )
    story.append(Spacer(1, 3 * mm))

    story.append(
        Paragraph(
            report_ui_text("report.summary.title", language=lang), styles["Heading2"]
        )
    )
    story.append(_score_overview_table(report.rule_evaluations, language=lang))
    story.append(Spacer(1, 4 * mm))

    base_preview = str((report.artifacts or {}).get("base_preview", ""))
    if base_preview:
        story.append(PageBreak())
        story.append(
            Paragraph(
                report_ui_text("report.sst_preview", language=lang), styles["Heading2"]
            )
        )
        story.append(Spacer(1, 2 * mm))
        _append_preview_if_exists(
            story,
            image_path=base_preview,
            width_mm=doc.width / mm,
            max_height_mm=max(80.0, (doc.height / mm) - 18.0),
            title="",
            styles=styles,
        )

    rule_images = (report.artifacts or {}).get("rule_images", {})
    if not isinstance(rule_images, dict):
        rule_images = {}
    rule_page_width = doc.width
    rule_page_height = max(90 * mm, doc.height - 2 * mm)

    for idx, evaluation in enumerate(report.rule_evaluations, start=1):
        rule_image_path = str(rule_images.get(evaluation.rule_id, ""))
        has_visual_page = bool(rule_image_path and Path(rule_image_path).exists())
        story.append(PageBreak())
        story.append(
            _rule_analysis_page_flowable(
                idx=idx,
                evaluation=evaluation,
                language=lang,
                styles=styles,
                page_width=rule_page_width,
                page_height=rule_page_height,
            )
        )
        if has_visual_page:
            story.append(PageBreak())
            story.extend(
                _rule_visual_page_flowable(
                    idx=idx,
                    evaluation=evaluation,
                    language=lang,
                    styles=styles,
                    page_width=rule_page_width,
                    page_height=rule_page_height,
                    image_path=rule_image_path,
                )
            )

    story.append(PageBreak())
    story.append(
        Paragraph(
            report_ui_text("report.solver.section_title", language=lang),
            styles["Heading2"],
        )
    )
    story.append(
        Paragraph(
            report_ui_text("report.solver.section_desc", language=lang),
            styles["BodySmall"],
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(_solver_reference_table(report.rule_evaluations, language=lang))

    story.append(Spacer(1, 5 * mm))
    story.append(
        Paragraph(
            report_ui_text("report.validations.section_title", language=lang),
            styles["Heading2"],
        )
    )
    story.append(_validation_table(report.validations, language=lang))

    story.append(PageBreak())
    story.append(
        Paragraph(
            report_ui_text("report.appendix.grid_title", language=lang),
            styles["Heading2"],
        )
    )
    header = ["Row"] + report.panel_names
    grid_rows = [header]
    for row_idx, row in enumerate(report.grid):
        grid_rows.append([str(row_idx + 1)] + [str(cell) for cell in row])
    grid_table = Table(grid_rows, repeatRows=1)
    grid_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003049")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), PDF_FONT_BOLD),
                ("GRID", (0, 0), (-1, -1), 0.2, colors.HexColor("#6C757D")),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(grid_table)

    doc.build(
        story,
        onFirstPage=lambda canvas, _doc: _draw_page_chrome(canvas, _doc, language=lang),
        onLaterPages=lambda canvas, _doc: _draw_page_chrome(
            canvas, _doc, language=lang
        ),
    )
    return str(out)


__all__ = ["build_detailed_pdf_report"]
