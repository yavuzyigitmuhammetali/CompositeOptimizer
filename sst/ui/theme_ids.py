from __future__ import annotations


THEME_LIGHT = "light"
THEME_GRAPHITE = "graphite"
THEME_NIGHT = "night"
THEME_OBSIDIAN = "obsidian"
THEME_EMBER = "ember"
DEFAULT_THEME = THEME_LIGHT


def available_theme_ids() -> tuple[str, ...]:
    return (
        THEME_LIGHT,
        THEME_GRAPHITE,
        THEME_NIGHT,
        THEME_OBSIDIAN,
        THEME_EMBER,
    )


def normalize_theme_id(theme_id: str | None) -> str:
    candidate = str(theme_id or "").strip().lower()
    if candidate in available_theme_ids():
        return candidate
    return DEFAULT_THEME


def is_dark_theme(theme_id: str | None) -> bool:
    normalized = normalize_theme_id(theme_id)
    return normalized in {THEME_NIGHT, THEME_OBSIDIAN, THEME_EMBER}


__all__ = [
    "DEFAULT_THEME",
    "THEME_EMBER",
    "THEME_GRAPHITE",
    "THEME_LIGHT",
    "THEME_NIGHT",
    "THEME_OBSIDIAN",
    "available_theme_ids",
    "is_dark_theme",
    "normalize_theme_id",
]
