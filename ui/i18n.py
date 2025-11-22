"""
Internationalization (i18n) Module for Composite Optimizer.
Provides multi-language support (Turkish/English).

Usage:
    lang_manager = LanguageManager()
    lang_manager.set_language('TR')
    title = lang_manager.get_text('WINDOW_TITLE')
"""

from typing import Dict, Optional


# ============================================================================
# TRANSLATION DICTIONARIES
# ============================================================================

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    'EN': {
        # Window & Application
        'WINDOW_TITLE': 'Aerospace Composite Optimizer',
        'COMPANY_NAME': 'TUSAŞ / BOEING',
        'APP_SUBTITLE': 'Digital Engineering Platform',

        # Main Sections
        'SECTION_SETTINGS': 'Optimization Settings',
        'SECTION_VISUALIZATION': 'Stacking Sequence Table (SST) Visualization',
        'SECTION_CONSOLE': 'Optimization Log Console',

        # Group Boxes
        'GRP_PLY_COUNTS': 'Target Ply Counts',
        'GRP_RULES': 'Design Rules',
        'GRP_ADVANCED': 'Advanced Settings',

        # Labels - Ply Counts
        'LBL_PLY_0': '0° Plies:',
        'LBL_PLY_90': '90° Plies:',
        'LBL_PLY_45': '+45° Plies:',
        'LBL_PLY_M45': '-45° Plies:',

        # Labels - Rules
        'LBL_SYMMETRY': 'Enforce Symmetry',
        'LBL_BALANCE': 'Enforce Balance (±45° equal)',
        'LBL_TEN_PERCENT': '10% Rule (Each angle ≥10%)',
        'LBL_DAMTOL': 'Damtol Rule (No 0° on surface)',
        'LBL_CONTIGUITY': 'Max Contiguity:',

        # Labels - Advanced
        'LBL_PANELS': 'Number of Panels:',
        'LBL_GENERATIONS': 'GA Generations:',
        'LBL_POPULATION': 'Population Size:',
        'LBL_LANGUAGE': 'Language:',

        # Buttons
        'BTN_START': 'START OPTIMIZATION',
        'BTN_STOP': 'STOP',
        'BTN_RESET': 'Reset',
        'BTN_EXPORT': 'Export',

        # Status Messages
        'STATUS_READY': 'Ready to optimize. Configure inputs and press Start.',
        'STATUS_RUNNING': 'Optimization running...',
        'STATUS_STOPPING': 'Stopping optimization...',
        'STATUS_COMPLETE': 'Optimization completed successfully!',
        'STATUS_FAILED': 'Optimization failed.',

        # Progress Bar
        'PROGRESS_READY': 'Ready - 0%',
        'PROGRESS_RUNNING': 'Running - {progress}%',
        'PROGRESS_GEN': 'Gen {gen}/{max_gen} - Fitness: {fitness:.6f} ({progress}%)',
        'PROGRESS_COMPLETE': 'Complete - 100%',

        # Dialog Titles
        'DIALOG_ERROR': 'Error',
        'DIALOG_WARNING': 'Warning',
        'DIALOG_SUCCESS': 'Success',
        'DIALOG_INFO': 'Information',

        # Validation Messages
        'VALIDATION_FAILED': 'Input Validation Failed',
        'VALIDATION_FAILED_DETAIL': 'Input Validation Failed:\n\n{errors}',

        # Success Messages
        'SUCCESS_TITLE': 'Optimization Complete',
        'SUCCESS_MESSAGE': 'Optimization complete! SST visualization displayed.',

        # Tooltips
        'TIP_PLY_0': 'Number of 0° oriented plies in the laminate',
        'TIP_PLY_90': 'Number of 90° oriented plies in the laminate',
        'TIP_PLY_45': 'Number of +45° oriented plies in the laminate',
        'TIP_PLY_M45': 'Number of -45° oriented plies in the laminate',
        'TIP_SYMMETRY': 'Stack must be symmetric (mirror at midplane)',
        'TIP_BALANCE': 'Equal numbers of +45° and -45° plies',
        'TIP_TEN_PERCENT': 'Each orientation must be at least 10% of total',
        'TIP_DAMTOL': 'Prevents 0° plies on outer surface (damage tolerance)',
        'TIP_CONTIGUITY': 'Maximum number of consecutive plies with same orientation',
        'TIP_PANELS': 'Number of structural panels in the SST',
        'TIP_GENERATIONS': 'Number of genetic algorithm iterations',
        'TIP_POPULATION': 'Size of genetic algorithm population',

        # Chart Elements
        'CHART_TITLE': 'Stacking Sequence Table (SST) - Optimized',
        'CHART_YLABEL': 'Ply Index (0 = Outer Surface)',
        'CHART_PANEL_PREFIX': 'P',
        'LEGEND_0': '0°',
        'LEGEND_90': '90°',
        'LEGEND_45': '+45°',
        'LEGEND_M45': '-45°',
        'LEGEND_DROP': 'Dropped',

        # Placeholder Text
        'PLACEHOLDER_VIS': 'Optimization Result Will Appear Here',
        'PLACEHOLDER_RUNNING': 'Optimization in Progress...',
    },

    'TR': {
        # Window & Application
        'WINDOW_TITLE': 'Havacılık Kompozit Optimizasyonu',
        'COMPANY_NAME': 'TUSAŞ / BOEING',
        'APP_SUBTITLE': 'Dijital Mühendislik Platformu',

        # Main Sections
        'SECTION_SETTINGS': 'Optimizasyon Ayarları',
        'SECTION_VISUALIZATION': 'İstif Sırası Tablosu (SST) Görselleştirme',
        'SECTION_CONSOLE': 'Optimizasyon Kayıt Konsolu',

        # Group Boxes
        'GRP_PLY_COUNTS': 'Hedef Tabaka Sayıları',
        'GRP_RULES': 'Tasarım Kuralları',
        'GRP_ADVANCED': 'Gelişmiş Ayarlar',

        # Labels - Ply Counts
        'LBL_PLY_0': '0° Tabakalar:',
        'LBL_PLY_90': '90° Tabakalar:',
        'LBL_PLY_45': '+45° Tabakalar:',
        'LBL_PLY_M45': '-45° Tabakalar:',

        # Labels - Rules
        'LBL_SYMMETRY': 'Simetri Zorunluluğu',
        'LBL_BALANCE': 'Denge Zorunluluğu (±45° eşit)',
        'LBL_TEN_PERCENT': '%10 Kuralı (Her açı ≥%10)',
        'LBL_DAMTOL': 'Damtol Kuralı (Yüzeyde 0° yok)',
        'LBL_CONTIGUITY': 'Maks. Art Ardalık:',

        # Labels - Advanced
        'LBL_PANELS': 'Panel Sayısı:',
        'LBL_GENERATIONS': 'GA Nesil Sayısı:',
        'LBL_POPULATION': 'Popülasyon Boyutu:',
        'LBL_LANGUAGE': 'Dil:',

        # Buttons
        'BTN_START': 'OPTİMİZASYONU BAŞLAT',
        'BTN_STOP': 'DURDUR',
        'BTN_RESET': 'Sıfırla',
        'BTN_EXPORT': 'Dışa Aktar',

        # Status Messages
        'STATUS_READY': 'Optimizasyon için hazır. Girişleri yapılandırın ve Başlat\'a basın.',
        'STATUS_RUNNING': 'Optimizasyon çalışıyor...',
        'STATUS_STOPPING': 'Optimizasyon durduruluyor...',
        'STATUS_COMPLETE': 'Optimizasyon başarıyla tamamlandı!',
        'STATUS_FAILED': 'Optimizasyon başarısız oldu.',

        # Progress Bar
        'PROGRESS_READY': 'Hazır - %0',
        'PROGRESS_RUNNING': 'Çalışıyor - %{progress}',
        'PROGRESS_GEN': 'Nesil {gen}/{max_gen} - Uygunluk: {fitness:.6f} (%{progress})',
        'PROGRESS_COMPLETE': 'Tamamlandı - %100',

        # Dialog Titles
        'DIALOG_ERROR': 'Hata',
        'DIALOG_WARNING': 'Uyarı',
        'DIALOG_SUCCESS': 'Başarılı',
        'DIALOG_INFO': 'Bilgi',

        # Validation Messages
        'VALIDATION_FAILED': 'Giriş Doğrulama Başarısız',
        'VALIDATION_FAILED_DETAIL': 'Giriş Doğrulama Başarısız:\n\n{errors}',

        # Success Messages
        'SUCCESS_TITLE': 'Optimizasyon Tamamlandı',
        'SUCCESS_MESSAGE': 'Optimizasyon tamamlandı! SST görselleştirmesi gösteriliyor.',

        # Tooltips
        'TIP_PLY_0': 'Laminattaki 0° yönlü tabaka sayısı',
        'TIP_PLY_90': 'Laminattaki 90° yönlü tabaka sayısı',
        'TIP_PLY_45': 'Laminattaki +45° yönlü tabaka sayısı',
        'TIP_PLY_M45': 'Laminattaki -45° yönlü tabaka sayısı',
        'TIP_SYMMETRY': 'İstif simetrik olmalı (orta düzlemde ayna)',
        'TIP_BALANCE': 'Eşit sayıda +45° ve -45° tabaka',
        'TIP_TEN_PERCENT': 'Her yönelim toplamın en az %10\'u olmalı',
        'TIP_DAMTOL': 'Dış yüzeyde 0° tabakaları önler (hasar toleransı)',
        'TIP_CONTIGUITY': 'Aynı yönelimde ardışık tabakaların maksimum sayısı',
        'TIP_PANELS': 'SST\'deki yapısal panel sayısı',
        'TIP_GENERATIONS': 'Genetik algoritma iterasyon sayısı',
        'TIP_POPULATION': 'Genetik algoritma popülasyon boyutu',

        # Chart Elements
        'CHART_TITLE': 'İstif Sırası Tablosu (SST) - Optimize Edilmiş',
        'CHART_YLABEL': 'Tabaka İndeksi (0 = Dış Yüzey)',
        'CHART_PANEL_PREFIX': 'P',
        'LEGEND_0': '0°',
        'LEGEND_90': '90°',
        'LEGEND_45': '+45°',
        'LEGEND_M45': '-45°',
        'LEGEND_DROP': 'Düşürülmüş',

        # Placeholder Text
        'PLACEHOLDER_VIS': 'Optimizasyon Sonucu Burada Görünecek',
        'PLACEHOLDER_RUNNING': 'Optimizasyon Devam Ediyor...',
    }
}


# ============================================================================
# LANGUAGE MANAGER CLASS
# ============================================================================

class LanguageManager:
    """
    Manages application localization and language switching.
    Singleton pattern for global access.
    """

    _instance: Optional['LanguageManager'] = None

    def __new__(cls):
        """Ensure singleton instance."""
        if cls._instance is None:
            cls._instance = super(LanguageManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize with default language (English)."""
        if self._initialized:
            return

        self._current_language = 'EN'
        self._initialized = True

    def set_language(self, language_code: str) -> None:
        """
        Set the active language.

        Args:
            language_code: Language code ('EN' or 'TR')

        Raises:
            ValueError: If language code is not supported
        """
        language_code = language_code.upper()

        if language_code not in TRANSLATIONS:
            raise ValueError(f"Unsupported language: {language_code}. Available: {list(TRANSLATIONS.keys())}")

        self._current_language = language_code

    def get_language(self) -> str:
        """
        Get the current language code.

        Returns:
            str: Current language code ('EN' or 'TR')
        """
        return self._current_language

    def get_text(self, key: str, **kwargs) -> str:
        """
        Get translated text for a given key.

        Args:
            key: Translation key (e.g., 'WINDOW_TITLE')
            **kwargs: Optional format parameters for string interpolation

        Returns:
            str: Translated text (or key if not found)
        """
        translation = TRANSLATIONS.get(self._current_language, {}).get(key, key)

        # Apply string formatting if kwargs provided
        if kwargs:
            try:
                translation = translation.format(**kwargs)
            except KeyError:
                pass  # Return unformatted if keys don't match

        return translation

    def get_available_languages(self) -> Dict[str, str]:
        """
        Get list of available languages with their display names.

        Returns:
            dict: Dictionary of {code: display_name}
        """
        return {
            'EN': 'English',
            'TR': 'Türkçe'
        }


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

def tr(key: str, **kwargs) -> str:
    """
    Convenience function for getting translated text.
    Shorthand for LanguageManager().get_text()

    Args:
        key: Translation key
        **kwargs: Optional format parameters

    Returns:
        str: Translated text

    Example:
        >>> title = tr('WINDOW_TITLE')
        >>> msg = tr('PROGRESS_GEN', gen=10, max_gen=100, fitness=0.95, progress=10)
    """
    return LanguageManager().get_text(key, **kwargs)
