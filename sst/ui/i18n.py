"""Runtime translation management with persisted language preference."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from PySide6.QtCore import (
    QLibraryInfo,
    QLocale,
    QObject,
    QSettings,
    QTranslator,
    Signal,
)
from PySide6.QtWidgets import QApplication

from sst.locale_utils import (
    LANGUAGE_EN_US,
    LANGUAGE_SYSTEM,
    LANGUAGE_TR_TR,
    build_locale_resolution,
    normalize_requested_language,
)


@dataclass(frozen=True)
class LanguageOption:
    code: str
    label: str


LANGUAGE_OPTIONS: tuple[LanguageOption, ...] = (
    LanguageOption(LANGUAGE_SYSTEM, "System"),
    LanguageOption(LANGUAGE_EN_US, "English"),
    LanguageOption(LANGUAGE_TR_TR, "Türkçe"),
)


class TranslationManager(QObject):
    """Owns app and Qt translators and applies locale changes at runtime."""

    language_changed = Signal(str, str)

    def __init__(self, app: QApplication, *, i18n_dir: Path | None = None) -> None:
        super().__init__(app)
        self._app = app
        self._i18n_dir = i18n_dir or _default_i18n_dir()
        self._settings = QSettings()
        self._app_translator: QTranslator | None = None
        self._qt_translator: QTranslator | None = None
        self._current_language: str = LANGUAGE_EN_US
        self._effective_locale: str = QLocale.system().name()

    def supported_languages(self) -> Dict[str, str]:
        return {opt.code: opt.label for opt in LANGUAGE_OPTIONS}

    def saved_language(self) -> str:
        value = self._settings.value("ui/language", LANGUAGE_EN_US)
        if isinstance(value, bytes):
            value = value.decode("utf-8", errors="ignore")
        return normalize_requested_language(
            str(value or LANGUAGE_EN_US), fallback=LANGUAGE_EN_US
        )

    def current_language(self) -> str:
        return self._current_language

    def effective_locale(self) -> str:
        return self._effective_locale

    def apply_startup_language(self) -> None:
        self.set_language(self.saved_language(), persist=False)

    def set_language(self, code: str, *, persist: bool = True) -> bool:
        normalized = normalize_requested_language(code, fallback=LANGUAGE_SYSTEM)
        resolution = build_locale_resolution(
            normalized,
            system_locale=QLocale.system().name(),
        )

        app_translator = QTranslator(self)
        app_loaded = self._load_translator(
            translator=app_translator,
            prefix="sst_",
            locale_candidates=list(resolution.translator_candidates),
            directory=self._i18n_dir,
        )

        qt_translator = QTranslator(self)
        qt_loaded = self._load_translator(
            translator=qt_translator,
            prefix="qtbase_",
            locale_candidates=list(resolution.translator_candidates),
            directory=Path(
                QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
            ),
        )

        if self._app_translator is not None:
            self._app.removeTranslator(self._app_translator)
        if self._qt_translator is not None:
            self._app.removeTranslator(self._qt_translator)

        self._app_translator = app_translator if app_loaded else None
        self._qt_translator = qt_translator if qt_loaded else None

        if self._qt_translator is not None:
            self._app.installTranslator(self._qt_translator)
        if self._app_translator is not None:
            self._app.installTranslator(self._app_translator)

        self._current_language = normalized
        self._effective_locale = resolution.ui_locale

        if persist:
            self._settings.setValue("ui/language", normalized)
            self._settings.sync()

        self.language_changed.emit(self._current_language, self._effective_locale)
        return bool(app_loaded)

    @staticmethod
    def _locale_candidates(locale: str) -> list[str]:
        return list(
            build_locale_resolution(locale, system_locale=locale).translator_candidates
        )

    @staticmethod
    def _load_translator(
        *,
        translator: QTranslator,
        prefix: str,
        locale_candidates: list[str],
        directory: Path,
    ) -> bool:
        if not directory.exists():
            return False
        for locale in locale_candidates:
            if translator.load(f"{prefix}{locale}", str(directory)):
                return True
        return False


_TRANSLATION_MANAGER: TranslationManager | None = None


def get_translation_manager(app: QApplication) -> TranslationManager:
    global _TRANSLATION_MANAGER
    if _TRANSLATION_MANAGER is None:
        _TRANSLATION_MANAGER = TranslationManager(app)
    return _TRANSLATION_MANAGER


def _default_i18n_dir() -> Path:
    candidates: list[Path] = []
    if bool(getattr(sys, "frozen", False)):
        bundle_root = Path(sys.executable).resolve().parents[1]
        candidates.append(bundle_root / "Resources" / "i18n")
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(str(meipass)) / "i18n")
    candidates.append(Path(__file__).resolve().parents[2] / "i18n")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[-1]
