"""Excel visualizer for SST solutions."""
from __future__ import annotations

import pathlib
import sys
from typing import Dict, List

# Lazy import with fallback site-paths to tolerate missing env installs.
try:
    import xlsxwriter  # type: ignore
except ImportError:
    fallback_paths = [
        "/Library/Frameworks/Python.framework/Versions/3.12/lib/python3.12/site-packages",
    ]
    for p in fallback_paths:
        if pathlib.Path(p).exists():
            sys.path.append(p)
            try:
                import xlsxwriter  # type: ignore
                break
            except ImportError:
                continue
    else:
        raise

from sst_core import SSTInputData


def generate_excel_report(
    grid: List[List[str]],
    input_data: SSTInputData,
    validator_report: Dict[str, object],
    filename: str = "sst_output.xlsx",
) -> pathlib.Path:
    """Generate an Excel report with colored plies and validator summary."""
    path = pathlib.Path(filename).resolve()
    workbook = xlsxwriter.Workbook(path)
    ws = workbook.add_worksheet("Ply Table")

    # Formats
    fmt_header = workbook.add_format({"bold": True, "bg_color": "#DDDDDD"})
    fmt_drop = workbook.add_format({"bg_color": "#808080", "font_color": "white"})
    fmt_0 = workbook.add_format({"bg_color": "#00BCD4"})
    fmt_90 = workbook.add_format({"bg_color": "#FFEB3B"})
    fmt_45 = workbook.add_format({"bg_color": "#8BC34A"})
    fmt_m45 = workbook.add_format({"bg_color": "#E57373"})

    num_panels = len(grid)
    master_len = len(grid[0]) if grid else 0

    # Headers
    ws.write(0, 0, "Ply", fmt_header)
    for p in range(num_panels):
        ws.write(0, p + 1, f"Panel {p}", fmt_header)

    # Write grid transposed: rows = plies, cols = panels
    for k in range(master_len):
        ws.write(k + 1, 0, k)
        for p in range(num_panels):
            val = grid[p][k]
            cell = (k + 1, p + 1)
            ws.write(*cell, val)
            # Apply manual format per value
            if val == "-":
                ws.write(k + 1, p + 1, val, fmt_drop)
            elif val == "0":
                ws.write(k + 1, p + 1, val, fmt_0)
            elif val == "90":
                ws.write(k + 1, p + 1, val, fmt_90)
            elif val == "45":
                ws.write(k + 1, p + 1, val, fmt_45)
            elif val == "-45":
                ws.write(k + 1, p + 1, val, fmt_m45)

    # Info section
    info_col = num_panels + 3
    row = 0
    ws.write(row, info_col, "Validator Report", fmt_header)
    row += 1
    for key, val in validator_report.items():
        ws.write(row, info_col, f"{key}: {val}")
        row += 1

    ws.write(row, info_col, "Panel thicknesses:", fmt_header)
    row += 1
    ws.write(row, info_col, str(input_data.panel_thicknesses))

    workbook.close()
    return path
