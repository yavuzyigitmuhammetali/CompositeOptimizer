"""Runtime translation management with persisted language preference."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from PySide6.QtCore import QLibraryInfo, QLocale, QObject, QSettings, QTranslator, Signal
from PySide6.QtWidgets import QApplication

LANGUAGE_SYSTEM = "system"
LANGUAGE_EN_US = "en_US"
LANGUAGE_TR_TR = "tr_TR"


@dataclass(frozen=True)
class LanguageOption:
    code: str
    label: str


LANGUAGE_OPTIONS: tuple[LanguageOption, ...] = (
    LanguageOption(LANGUAGE_SYSTEM, "System"),
    LanguageOption(LANGUAGE_EN_US, "English"),
    LanguageOption(LANGUAGE_TR_TR, "Turkce"),
)


class TranslationManager(QObject):
    """Owns app and Qt translators and applies locale changes at runtime."""

    language_changed = Signal(str, str)

    def __init__(self, app: QApplication, *, i18n_dir: Path | None = None) -> None:
        super().__init__(app)
        self._app = app
        self._i18n_dir = i18n_dir or (Path(__file__).resolve().parents[2] / "i18n")
        self._settings = QSettings()
        self._app_translator: QTranslator | None = None
        self._qt_translator: QTranslator | None = None
        self._current_language: str = LANGUAGE_SYSTEM
        self._effective_locale: str = QLocale.system().name()

    def supported_languages(self) -> Dict[str, str]:
        return {opt.code: opt.label for opt in LANGUAGE_OPTIONS}

    def saved_language(self) -> str:
        value = self._settings.value("ui/language", LANGUAGE_SYSTEM)
        if isinstance(value, bytes):
            value = value.decode("utf-8", errors="ignore")
        code = str(value or LANGUAGE_SYSTEM)
        if code not in self.supported_languages():
            return LANGUAGE_SYSTEM
        return code

    def current_language(self) -> str:
        return self._current_language

    def effective_locale(self) -> str:
        return self._effective_locale

    def apply_startup_language(self) -> None:
        self.set_language(self.saved_language(), persist=False)

    def set_language(self, code: str, *, persist: bool = True) -> bool:
        normalized = str(code or LANGUAGE_SYSTEM)
        if normalized not in self.supported_languages():
            normalized = LANGUAGE_SYSTEM

        requested_locale = QLocale.system().name() if normalized == LANGUAGE_SYSTEM else normalized
        locale_candidates = self._locale_candidates(requested_locale)

        app_translator = QTranslator(self)
        app_loaded = self._load_translator(
            translator=app_translator,
            prefix="sst_",
            locale_candidates=locale_candidates,
            directory=self._i18n_dir,
        )

        qt_translator = QTranslator(self)
        qt_loaded = self._load_translator(
            translator=qt_translator,
            prefix="qtbase_",
            locale_candidates=locale_candidates,
            directory=Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)),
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
        self._effective_locale = locale_candidates[0]

        if persist:
            self._settings.setValue("ui/language", normalized)

        self.language_changed.emit(self._current_language, self._effective_locale)
        return bool(app_loaded)

    @staticmethod
    def _locale_candidates(locale: str) -> list[str]:
        base = str(locale or "").strip()
        if not base:
            base = LANGUAGE_EN_US
        parts = base.split("_", maxsplit=1)
        language_only = parts[0]
        candidates = [base]
        if language_only and language_only not in candidates:
            candidates.append(language_only)
        if LANGUAGE_EN_US not in candidates:
            candidates.append(LANGUAGE_EN_US)
        if "en" not in candidates:
            candidates.append("en")
        return candidates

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
