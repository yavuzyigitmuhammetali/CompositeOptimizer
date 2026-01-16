from __future__ import annotations

from typing import Iterable, List, Optional

import os
import tempfile

os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mplconfig"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


ANGLE_COLORS = {
    "+45": "#F2C84B",
    "-45": "#43A047",
    "90": "#90CAF9",
    "0": "#E53935",
}
TEXT_MAP = {
    "+45": "45",
    "-45": "-45",
    "90": "90",
    "0": "0",
}


def _validate_grid(grid: List[List[str]], panels: List[str]) -> None:
    if not grid:
        raise ValueError("Grid is empty.")
    row_len = len(grid[0])
    if row_len != len(panels):
        raise ValueError(
            f"Grid column count {row_len} does not match panels length {len(panels)}."
        )
    for r, row in enumerate(grid):
        if len(row) != row_len:
            raise ValueError(f"Row {r} length {len(row)} does not match grid width {row_len}.")


def _symmetry_line_y(row_count: int, header_h: float) -> float:
    if row_count % 2 == 0:
        return header_h + row_count / 2
    return header_h + row_count / 2


def render_sst(
    *,
    panels: Iterable[str],
    grid: List[List[str]],
    output_path: str,
    symmetry_line: bool = True,
    title: Optional[str] = None,
    dpi: int = 120,
) -> None:
    panel_labels = list(panels)
    _validate_grid(grid, panel_labels)

    rows = len(grid)
    cols = len(panel_labels)

    cell_w_px = 60
    cell_h_px = 32
    header_h_px = 36
    header_h = header_h_px / cell_h_px

    width_px = max(1, cols * cell_w_px)
    height_px = max(1, int((rows + header_h) * cell_h_px))

    fig_w = width_px / dpi
    fig_h = height_px / dpi

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=dpi)
    ax.set_xlim(0, cols)
    ax.set_ylim(0, rows + header_h)
    ax.invert_yaxis()
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)

    edge_color = "#2E2E2E"
    grid_lw = 0.6
    font_size = max(8, int(cell_h_px * 0.35))
    header_font_size = max(9, int(header_h_px * 0.35))

    # Header row
    for c, label in enumerate(panel_labels):
        rect = Rectangle(
            (c, 0),
            1,
            header_h,
            facecolor="#F5F5F5",
            edgecolor=edge_color,
            linewidth=grid_lw,
        )
        ax.add_patch(rect)
        ax.text(
            c + 0.5,
            header_h / 2,
            label,
            ha="center",
            va="center",
            fontsize=header_font_size,
            fontweight="bold",
            color="#1A1A1A",
        )

    # Cells
    for r in range(rows):
        for c in range(cols):
            val = grid[r][c]
            face = ANGLE_COLORS.get(val, "#FFFFFF")
            rect = Rectangle(
                (c, header_h + r),
                1,
                1,
                facecolor=face,
                edgecolor=edge_color,
                linewidth=grid_lw,
            )
            ax.add_patch(rect)
            if val != "DROP":
                text = TEXT_MAP.get(val, val)
                ax.text(
                    c + 0.5,
                    header_h + r + 0.5,
                    text,
                    ha="center",
                    va="center",
                    fontsize=font_size,
                    color="#111111",
                )

    if symmetry_line:
        y = _symmetry_line_y(rows, header_h)
        ax.hlines(
            y,
            0,
            cols,
            colors="#111111",
            linewidth=1.2,
            linestyles="solid",
        )
        ax.text(
            cols - 0.05,
            y - 0.15,
            "SYMMETRY LINE",
            ha="right",
            va="bottom",
            fontsize=max(8, int(cell_h_px * 0.32)),
            color="#111111",
            bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85),
        )

    if title:
        ax.text(
            0.02,
            0.02,
            title,
            transform=ax.transAxes,
            ha="left",
            va="bottom",
            fontsize=max(9, int(cell_h_px * 0.32)),
            color="#111111",
            bbox=dict(facecolor="white", edgecolor="none", pad=2, alpha=0.9),
        )

    fig.savefig(output_path, dpi=dpi)
    plt.close(fig)
