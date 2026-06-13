from __future__ import annotations

from dataclasses import dataclass

LANGUAGE_SYSTEM = "system"
LANGUAGE_EN_US = "en_US"
LANGUAGE_TR_TR = "tr_TR"

SHIPPED_LOCALES: tuple[str, ...] = (
    LANGUAGE_EN_US,
    LANGUAGE_TR_TR,
)


@dataclass(frozen=True)
class LocaleResolution:
    requested_code: str
    ui_locale: str
    language: str
    translator_candidates: tuple[str, ...]


def normalize_requested_language(
    code: str | None, *, fallback: str = LANGUAGE_EN_US
) -> str:
    text = str(code or "").strip()
    if not text:
        return fallback
    lowered = text.replace("-", "_").lower()
    if lowered == LANGUAGE_SYSTEM:
        return LANGUAGE_SYSTEM
    if lowered.startswith("tr"):
        return LANGUAGE_TR_TR
    if lowered.startswith("en"):
        return LANGUAGE_EN_US
    return fallback


def normalize_locale_name(locale: str | None, *, fallback: str = LANGUAGE_EN_US) -> str:
    text = str(locale or "").strip().replace("-", "_")
    if not text:
        return fallback
    if "_" not in text:
        return text.lower()
    language, region = text.split("_", maxsplit=1)
    language = language.lower().strip()
    region = region.upper().strip()
    if not language:
        return fallback
    if not region:
        return language
    return f"{language}_{region}"


def resolve_supported_locale(locale: str | None) -> str:
    normalized = normalize_locale_name(locale, fallback=LANGUAGE_EN_US)
    if normalized.startswith("tr"):
        return LANGUAGE_TR_TR
    return LANGUAGE_EN_US


def build_locale_resolution(
    code: str | None,
    *,
    system_locale: str | None = None,
) -> LocaleResolution:
    requested = normalize_requested_language(code, fallback=LANGUAGE_SYSTEM)
    raw_locale = (
        normalize_locale_name(system_locale, fallback=LANGUAGE_EN_US)
        if requested == LANGUAGE_SYSTEM
        else normalize_locale_name(requested, fallback=LANGUAGE_EN_US)
    )
    ui_locale = resolve_supported_locale(raw_locale)
    language = "tr" if ui_locale.startswith("tr") else "en"

    candidates: list[str] = []
    for candidate in (
        raw_locale,
        raw_locale.split("_", maxsplit=1)[0],
        ui_locale,
        ui_locale.split("_", maxsplit=1)[0],
        LANGUAGE_EN_US,
        "en",
    ):
        text = str(candidate or "").strip()
        if text and text not in candidates:
            candidates.append(text)

    return LocaleResolution(
        requested_code=requested,
        ui_locale=ui_locale,
        language=language,
        translator_candidates=tuple(candidates),
    )


def locale_language(code: str | None, *, system_locale: str | None = None) -> str:
    return build_locale_resolution(code, system_locale=system_locale).language


__all__ = [
    "LANGUAGE_EN_US",
    "LANGUAGE_SYSTEM",
    "LANGUAGE_TR_TR",
    "LocaleResolution",
    "SHIPPED_LOCALES",
    "build_locale_resolution",
    "locale_language",
    "normalize_locale_name",
    "normalize_requested_language",
    "resolve_supported_locale",
]
