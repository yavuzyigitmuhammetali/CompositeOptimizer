from __future__ import annotations

from typing import Dict, Iterable, List, Optional

import os
import tempfile

os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mplconfig"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


ANGLE_COLORS = {
    "+45": "#F6BD60",
    "-45": "#84A59D",
    "90": "#8ECAE6",
    "0": "#F28482",
    "DROP": "#E9ECEF",
}

TEXT_MAP = {
    "+45": "45",
    "-45": "-45",
    "90": "90",
    "0": "0",
}

HIGHLIGHT_COLORS = {
    "critical": "#D62828",
    "warning": "#F77F00",
    "info": "#1D4ED8",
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
            raise ValueError(
                f"Row {r} length {len(row)} does not match grid width {row_len}."
            )


def _symmetry_line_y(row_count: int, header_h: float) -> float:
    return header_h + row_count / 2


def render_annotated_sst(
    *,
    panels: Iterable[str],
    grid: List[List[str]],
    output_path: str,
    highlights: Optional[List[Dict[str, object]]] = None,
    title: Optional[str] = None,
    symmetry_line: bool = True,
    dpi: int = 220,
) -> None:
    panel_labels = list(panels)
    _validate_grid(grid, panel_labels)

    rows = len(grid)
    cols = len(panel_labels)

    target_width_px = 1600
    cell_w_px = max(110, int(target_width_px / max(1, cols)))
    cell_w_px = min(cell_w_px, 240)
    cell_h_px = max(64, int(cell_w_px * 0.82))
    header_h_px = max(52, int(cell_h_px * 1.1))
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

    edge_color = "#475569"
    grid_lw = 0.85
    font_size = min(18, max(8, int(cell_h_px * 0.18)))
    header_font_size = min(22, max(10, int(header_h_px * 0.2)))

    for c, label in enumerate(panel_labels):
        rect = Rectangle(
            (c, 0),
            1,
            header_h,
            facecolor="#F8FAFC",
            edgecolor=edge_color,
            linewidth=grid_lw,
        )
        ax.add_patch(rect)
        ax.text(
            c + 0.5,
            header_h / 2,
            str(label),
            ha="center",
            va="center",
            fontsize=header_font_size,
            fontweight="bold",
            color="#0F172A",
        )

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
                ax.text(
                    c + 0.5,
                    header_h + r + 0.5,
                    TEXT_MAP.get(val, val),
                    ha="center",
                    va="center",
                    fontsize=font_size,
                    color="#0F172A",
                )

    highlight_map: Dict[tuple[int, int], List[Dict[str, object]]] = {}
    for item in highlights or []:
        try:
            row = int(item.get("row", -1))
            panel = int(item.get("panel", -1))
        except Exception:
            continue
        if row < 0 or panel < 0 or row >= rows or panel >= cols:
            continue
        highlight_map.setdefault((row, panel), []).append(item)

    for (row, panel), entries in highlight_map.items():
        severity = str(entries[0].get("severity", "warning")).strip().lower()
        color = str(
            entries[0].get(
                "color", HIGHLIGHT_COLORS.get(severity, HIGHLIGHT_COLORS["warning"])
            )
        )
        glow = Rectangle(
            (panel - 0.01, header_h + row - 0.01),
            1.02,
            1.02,
            facecolor=color,
            edgecolor="none",
            alpha=0.22,
            zorder=5,
        )
        ax.add_patch(glow)
        rect = Rectangle(
            (panel, header_h + row),
            1,
            1,
            facecolor=color,
            edgecolor=color,
            linewidth=2.2,
            alpha=0.20,
            zorder=6,
        )
        ax.add_patch(rect)
        border = Rectangle(
            (panel, header_h + row),
            1,
            1,
            fill=False,
            edgecolor=color,
            linewidth=2.6,
            zorder=7,
        )
        ax.add_patch(border)
        inner_border = Rectangle(
            (panel + 0.035, header_h + row + 0.035),
            0.93,
            0.93,
            fill=False,
            edgecolor="#FFFFFF",
            linewidth=1.0,
            zorder=8,
        )
        ax.add_patch(inner_border)
        labels = [str(entry.get("label", "")).strip() for entry in entries]
        labels = [label for label in labels if label]
        if labels:
            first = labels[0]
            label_text = first if len(labels) == 1 else f"{first}+{len(labels) - 1}"
            ax.text(
                panel + 0.08,
                header_h + row + 0.10,
                label_text,
                ha="left",
                va="top",
                fontsize=max(8, min(12, font_size - 1)),
                fontweight="bold",
                color="#0F172A",
                bbox=dict(
                    facecolor="white",
                    edgecolor=color,
                    linewidth=1.2,
                    pad=1.4,
                    alpha=0.98,
                ),
                zorder=10,
            )

    if symmetry_line:
        y = _symmetry_line_y(rows, header_h)
        ax.hlines(
            y,
            0,
            cols,
            colors="#1E293B",
            linewidth=1.4,
            linestyles="solid",
        )
        ax.text(
            cols - 0.05,
            y - 0.12,
            "SYMMETRY LINE",
            ha="right",
            va="bottom",
            fontsize=min(14, max(8, int(cell_h_px * 0.14))),
            color="#0F172A",
            bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.9),
        )

    if title:
        ax.text(
            0.02,
            0.02,
            str(title),
            transform=ax.transAxes,
            ha="left",
            va="bottom",
            fontsize=min(13, max(9, int(cell_h_px * 0.15))),
            color="#0F172A",
            bbox=dict(
                facecolor="white", edgecolor="#CBD5E1", linewidth=0.4, pad=2, alpha=0.95
            ),
        )

    fig.savefig(output_path, dpi=dpi)
    plt.close(fig)


__all__ = ["HIGHLIGHT_COLORS", "render_annotated_sst"]
