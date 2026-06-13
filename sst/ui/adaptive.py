"""Adaptive layout helpers for viewport-aware desktop UI behavior."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from PySide6.QtWidgets import QWidget


class ViewportClass(str, Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


@dataclass(frozen=True)
class AdaptiveMetrics:
    width_px: int
    height_px: int
    device_pixel_ratio: float
    effective_width: int
    effective_height: int
    viewport: ViewportClass

    @property
    def compact_mode(self) -> bool:
        return self.viewport == ViewportClass.SMALL


def classify_effective_width(effective_width: int) -> ViewportClass:
    width = max(0, int(effective_width))
    if width < 980:
        return ViewportClass.SMALL
    if width < 1500:
        return ViewportClass.MEDIUM
    return ViewportClass.LARGE


def measure_viewport(widget: QWidget) -> AdaptiveMetrics:
    dpr = float(widget.devicePixelRatioF() or 1.0)
    width = max(int(widget.width()), int(widget.minimumWidth() or 0))
    height = max(int(widget.height()), int(widget.minimumHeight() or 0))
    effective_width = max(1, int(width / dpr))
    effective_height = max(1, int(height / dpr))
    viewport = classify_effective_width(effective_width)
    return AdaptiveMetrics(
        width_px=width,
        height_px=height,
        device_pixel_ratio=dpr,
        effective_width=effective_width,
        effective_height=effective_height,
        viewport=viewport,
    )


def horizontal_split_sizes(metrics: AdaptiveMetrics) -> list[int]:
    """Suggested left/right sizes for control/results splitters."""
    width = max(1, metrics.width_px)
    if metrics.viewport == ViewportClass.SMALL:
        left_ratio = 0.60
    elif metrics.viewport == ViewportClass.MEDIUM:
        left_ratio = 0.46
    else:
        left_ratio = 0.40
    left = max(220, int(width * left_ratio))
    right = max(96, width - left)
    return [left, right]


def vertical_split_sizes(metrics: AdaptiveMetrics) -> list[int]:
    """Suggested top/bottom sizes for stacked splitters in narrow viewports."""
    height = max(1, metrics.height_px)
    top = max(260, int(height * 0.42))
    bottom = max(260, height - top)
    return [top, bottom]
