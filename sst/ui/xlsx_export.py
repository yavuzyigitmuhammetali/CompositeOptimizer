from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
import math
from pathlib import Path
import re
from typing import Any, Mapping, Sequence
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

_XML_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_XML_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"

_INVALID_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")
_INVALID_XML_CHARS = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")


@dataclass(frozen=True)
class WorkbookCell:
    value: Any = ""
    style: str = "default"


@dataclass(frozen=True)
class WorksheetSpec:
    name: str
    rows: Sequence[Sequence[Any | WorkbookCell]]
    freeze_top_row: bool = False
    column_widths: Sequence[float] = ()
    row_heights: Mapping[int, float] = field(default_factory=dict)


_STYLE_IDS = {
    "default": 0,
    "bold": 1,
    "center": 2,
    "bold_center": 3,
    "wrap": 4,
    "bold_wrap": 5,
    "center_wrap": 6,
    "bold_center_wrap": 7,
    "grid_index": 8,
    "grid_header": 9,
    "grid_cell": 10,
    "grid_cell_0": 11,
    "grid_cell_90": 12,
    "grid_cell_p45": 13,
    "grid_cell_m45": 14,
    "grid_cell_drop": 15,
}


def write_workbook(output_path: str | Path, sheets: Sequence[WorksheetSpec]) -> None:
    if not sheets:
        raise ValueError("Workbook requires at least one worksheet.")

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    prepared_sheets = _prepare_sheets(sheets)
    timestamp = (
        datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )

    with ZipFile(destination, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml", _content_types_xml(len(prepared_sheets))
        )
        archive.writestr("_rels/.rels", _package_relationships_xml())
        archive.writestr("docProps/app.xml", _app_properties_xml())
        archive.writestr("docProps/core.xml", _core_properties_xml(timestamp))
        archive.writestr("xl/workbook.xml", _workbook_xml(prepared_sheets))
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            _workbook_relationships_xml(len(prepared_sheets)),
        )
        archive.writestr("xl/styles.xml", _styles_xml())
        for sheet_index, sheet in enumerate(prepared_sheets, start=1):
            archive.writestr(
                f"xl/worksheets/sheet{sheet_index}.xml",
                _worksheet_xml(sheet),
            )


def _prepare_sheets(sheets: Sequence[WorksheetSpec]) -> list[WorksheetSpec]:
    used_names: set[str] = set()
    prepared: list[WorksheetSpec] = []
    for index, sheet in enumerate(sheets, start=1):
        sheet_name = _unique_sheet_name(
            str(sheet.name or f"Sheet {index}"), used_names, index
        )
        prepared.append(
            WorksheetSpec(
                name=sheet_name,
                rows=sheet.rows,
                freeze_top_row=bool(sheet.freeze_top_row),
                column_widths=tuple(sheet.column_widths),
                row_heights=dict(sheet.row_heights),
            )
        )
    return prepared


def _unique_sheet_name(name: str, used_names: set[str], sheet_index: int) -> str:
    normalized = _INVALID_SHEET_CHARS.sub(" ", str(name or "")).strip().strip("'")
    normalized = re.sub(r"\s+", " ", normalized)
    if not normalized:
        normalized = f"Sheet {sheet_index}"
    normalized = normalized[:31] or f"Sheet {sheet_index}"

    candidate = normalized
    suffix_index = 2
    while candidate in used_names:
        suffix = f" ({suffix_index})"
        candidate = f"{normalized[: max(1, 31 - len(suffix))]}{suffix}"
        suffix_index += 1
    used_names.add(candidate)
    return candidate


def _content_types_xml(sheet_count: int) -> str:
    overrides = [
        '<Override PartName="/docProps/app.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>',
        '<Override PartName="/docProps/core.xml" '
        'ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    overrides.extend(
        (
            f'<Override PartName="/xl/worksheets/sheet{sheet_index}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        for sheet_index in range(1, int(sheet_count) + 1)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f"{''.join(overrides)}"
        "</Types>"
    )


def _package_relationships_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_PKG_REL_NS}">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
        'Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" '
        'Target="docProps/app.xml"/>'
        "</Relationships>"
    )


def _app_properties_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        "<Application>CompositeOptimizer</Application>"
        "</Properties>"
    )


def _core_properties_xml(timestamp: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        "<cp:coreProperties "
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        "<dc:creator>CompositeOptimizer</dc:creator>"
        "<cp:lastModifiedBy>CompositeOptimizer</cp:lastModifiedBy>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{escape(timestamp)}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{escape(timestamp)}</dcterms:modified>'
        "</cp:coreProperties>"
    )


def _workbook_xml(sheets: Sequence[WorksheetSpec]) -> str:
    sheet_nodes = []
    for sheet_index, sheet in enumerate(sheets, start=1):
        sheet_nodes.append(
            f'<sheet name="{escape(sheet.name)}" sheetId="{sheet_index}" r:id="rId{sheet_index}"/>'
        )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{_XML_NS_MAIN}" xmlns:r="{_XML_NS_REL}">'
        "<workbookPr/>"
        '<bookViews><workbookView xWindow="0" yWindow="0" windowWidth="28800" windowHeight="17280"/></bookViews>'
        f"<sheets>{''.join(sheet_nodes)}</sheets>"
        "</workbook>"
    )


def _workbook_relationships_xml(sheet_count: int) -> str:
    relationships = [
        (
            f'<Relationship Id="rId{sheet_index}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{sheet_index}.xml"/>'
        )
        for sheet_index in range(1, int(sheet_count) + 1)
    ]
    relationships.append(
        f'<Relationship Id="rId{int(sheet_count) + 1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_PKG_REL_NS}">'
        f"{''.join(relationships)}"
        "</Relationships>"
    )


def _styles_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<styleSheet xmlns="{_XML_NS_MAIN}">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/><family val="2"/><scheme val="minor"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
        "</fonts>"
        '<fills count="7">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF5F5F5"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFE53935"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF90CAF9"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF2C84B"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF43A047"/><bgColor indexed="64"/></patternFill></fill>'
        "</fills>"
        '<borders count="2">'
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
        "<border>"
        '<left style="thin"><color rgb="FF2E2E2E"/></left>'
        '<right style="thin"><color rgb="FF2E2E2E"/></right>'
        '<top style="thin"><color rgb="FF2E2E2E"/></top>'
        '<bottom style="thin"><color rgb="FF2E2E2E"/></bottom>'
        "<diagonal/>"
        "</border>"
        "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="16">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
        '<alignment wrapText="1" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1">'
        '<alignment wrapText="1" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center" wrapText="1"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center" wrapText="1"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center" wrapText="1"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="5" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="6" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="2" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="center" vertical="center"/>'
        "</xf>"
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        '<dxfs count="0"/>'
        '<tableStyles count="0" defaultTableStyle="TableStyleMedium2" defaultPivotStyle="PivotStyleLight16"/>'
        "</styleSheet>"
    )


def _worksheet_xml(sheet: WorksheetSpec) -> str:
    normalized_rows = [[_coerce_cell(cell) for cell in row] for row in sheet.rows]
    row_count = len(normalized_rows)
    col_count = max((len(row) for row in normalized_rows), default=1)
    dimension = f"A1:{_column_name(col_count)}{row_count}" if row_count > 0 else "A1"

    row_nodes: list[str] = []
    for row_index, row in enumerate(normalized_rows, start=1):
        row_attrs = [f'r="{row_index}"']
        height = sheet.row_heights.get(row_index)
        if height is not None:
            row_attrs.append(f'ht="{float(height):g}"')
            row_attrs.append('customHeight="1"')
        cell_nodes = [
            _cell_xml(cell=cell, row_index=row_index, col_index=col_index)
            for col_index, cell in enumerate(row, start=1)
        ]
        row_nodes.append(f"<row {' '.join(row_attrs)}>{''.join(cell_nodes)}</row>")

    cols_xml = ""
    if sheet.column_widths:
        columns = []
        for col_index, width in enumerate(sheet.column_widths, start=1):
            if width is None:
                continue
            columns.append(
                f'<col min="{col_index}" max="{col_index}" width="{float(width):g}" customWidth="1"/>'
            )
        if columns:
            cols_xml = f"<cols>{''.join(columns)}</cols>"

    sheet_views = '<sheetViews><sheetView workbookViewId="0">'
    if sheet.freeze_top_row and row_count > 0:
        sheet_views += (
            '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
            '<selection pane="bottomLeft" activeCell="A2" sqref="A2"/>'
        )
    sheet_views += "</sheetView></sheetViews>"

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<worksheet xmlns="{_XML_NS_MAIN}">'
        f'<dimension ref="{dimension}"/>'
        f"{sheet_views}"
        '<sheetFormatPr defaultRowHeight="15"/>'
        f"{cols_xml}"
        f"<sheetData>{''.join(row_nodes)}</sheetData>"
        "</worksheet>"
    )


def _coerce_cell(value: Any | WorkbookCell) -> WorkbookCell:
    if isinstance(value, WorkbookCell):
        style = value.style if value.style in _STYLE_IDS else "default"
        return WorkbookCell(value=value.value, style=style)
    return WorkbookCell(value=value)


def _cell_xml(*, cell: WorkbookCell, row_index: int, col_index: int) -> str:
    ref = f"{_column_name(col_index)}{row_index}"
    style_id = _STYLE_IDS.get(cell.style, 0)
    value = cell.value

    if value is None or value == "":
        return f'<c r="{ref}" s="{style_id}"/>'
    if isinstance(value, bool):
        return f'<c r="{ref}" s="{style_id}" t="b"><v>{1 if value else 0}</v></c>'
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
        if math.isfinite(number):
            if isinstance(value, int):
                numeric_text = str(value)
            else:
                numeric_text = f"{number:.15g}"
            return f'<c r="{ref}" s="{style_id}"><v>{numeric_text}</v></c>'

    text = _xml_text(value)
    return (
        f'<c r="{ref}" s="{style_id}" t="inlineStr">'
        f'<is><t xml:space="preserve">{text}</t></is>'
        "</c>"
    )


def _xml_text(value: Any) -> str:
    text = str(value)
    text = _INVALID_XML_CHARS.sub("", text)
    return escape(text)


def _column_name(index: int) -> str:
    if index <= 0:
        return "A"
    name = ""
    current = int(index)
    while current > 0:
        current, remainder = divmod(current - 1, 26)
        name = chr(ord("A") + remainder) + name
    return name
