from __future__ import annotations

from functools import lru_cache
import re
from typing import Dict, Iterable, Tuple

from sst.locale_utils import build_locale_resolution

from .report_translations import EXACT_TRANSLATIONS, REGEX_TRANSLATIONS, UI_TRANSLATIONS
from .types import DetailedEvaluationReport


@lru_cache(maxsize=32)
def normalize_report_language(language: str | None) -> str:
    return build_locale_resolution(language).language


@lru_cache(maxsize=32)
def normalize_report_locale(language: str | None) -> str:
    return build_locale_resolution(language).ui_locale


def report_ui_text(key: str, *, language: str, **kwargs: object) -> str:
    lang = normalize_report_language(language)
    table = UI_TRANSLATIONS.get(lang, {})
    fallback = UI_TRANSLATIONS.get("en", {})
    template = table.get(key) or fallback.get(key) or key
    try:
        return str(template).format(**kwargs)
    except Exception:
        return str(template)


@lru_cache(maxsize=8)
def _compiled_regex_translations(
    language: str,
) -> Tuple[Tuple[re.Pattern[str], str], ...]:
    lang = normalize_report_language(language)
    entries = REGEX_TRANSLATIONS.get(lang, [])
    out = []
    for pattern, replacement in entries:
        try:
            out.append((re.compile(str(pattern)), str(replacement)))
        except Exception:
            continue
    return tuple(out)


def _regex_translations(language: str) -> Iterable[Tuple[re.Pattern[str], str]]:
    return _compiled_regex_translations(language)


@lru_cache(maxsize=4096)
def _canonicalize_turkish_source_text(value: str) -> str:
    text = str(value)
    exact = EXACT_TRANSLATIONS.get("tr", {})
    mapped = exact.get(text)
    if mapped is not None:
        return str(mapped)

    for pattern, replacement in _regex_translations("tr"):
        match = pattern.match(text)
        if match is None:
            continue
        try:
            return replacement.format(**match.groupdict())
        except Exception:
            return replacement
    return text


@lru_cache(maxsize=8192)
def _localize_text_cached(raw_text: str, lang: str) -> str:
    raw_text = str(raw_text)
    text = _canonicalize_turkish_source_text(raw_text)
    if lang == "tr":
        return text

    exact = EXACT_TRANSLATIONS.get(lang, {})
    mapped = exact.get(text)
    if mapped is None and raw_text != text:
        mapped = exact.get(raw_text)
    if mapped is not None:
        return str(mapped)

    for candidate in (text, raw_text):
        for pattern, replacement in _regex_translations(lang):
            match = pattern.match(candidate)
            if match is None:
                continue
            try:
                return replacement.format(**match.groupdict())
            except Exception:
                return replacement
    return text


def localize_text(value: str, *, language: str) -> str:
    return _localize_text_cached(str(value), normalize_report_language(language))


def localize_report(
    report: DetailedEvaluationReport, *, language: str
) -> DetailedEvaluationReport:
    locale_code = normalize_report_locale(language)
    lang = normalize_report_language(locale_code)
    report.metadata["language"] = lang
    report.metadata["locale"] = locale_code

    report.notes = [localize_text(note, language=lang) for note in report.notes]

    for evaluation in report.rule_evaluations:
        evaluation.display_name = localize_text(evaluation.display_name, language=lang)
        evaluation.explanation = localize_text(evaluation.explanation, language=lang)
        for finding in evaluation.findings:
            finding.title = localize_text(finding.title, language=lang)
            finding.message = localize_text(finding.message, language=lang)

    for finding in report.validations:
        finding.title = localize_text(finding.title, language=lang)
        finding.message = localize_text(finding.message, language=lang)

    return report


__all__ = [
    "localize_report",
    "localize_text",
    "normalize_report_language",
    "normalize_report_locale",
    "report_ui_text",
]
