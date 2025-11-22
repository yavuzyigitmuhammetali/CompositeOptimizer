#!/usr/bin/env python3
"""
Demo Script: TUSAŞ Digital Cockpit GUI Features
Demonstrates the new Phase 9 styling and internationalization.
"""

def demo_color_palette():
    """Display the TUSAŞ color palette."""
    from ui.styles import (
        TUSAS_NAVY, TUSAS_RED, DEEP_SPACE, DARK_GREY,
        TEXT_WHITE, TEXT_OFF_WHITE, VIS_PRIMARY
    )

    print("=" * 60)
    print("TUSAŞ/BOEING COLOR PALETTE")
    print("=" * 60)
    print(f"Primary Navy:      {TUSAS_NAVY}")
    print(f"Accent Red:        {TUSAS_RED}")
    print(f"Deep Space:        {DEEP_SPACE}")
    print(f"Dark Grey:         {DARK_GREY}")
    print(f"Text White:        {TEXT_WHITE}")
    print(f"Text Off-White:    {TEXT_OFF_WHITE}")
    print(f"HUD Cyan:          {VIS_PRIMARY}")
    print()


def demo_translations():
    """Demonstrate internationalization features."""
    from ui.i18n import LanguageManager, tr

    print("=" * 60)
    print("INTERNATIONALIZATION DEMO")
    print("=" * 60)

    lang = LanguageManager()

    # English
    lang.set_language('EN')
    print("\n[ENGLISH]")
    print(f"Window Title:      {tr('WINDOW_TITLE')}")
    print(f"Company:           {tr('COMPANY_NAME')}")
    print(f"Start Button:      {tr('BTN_START')}")
    print(f"Ply Counts Group:  {tr('GRP_PLY_COUNTS')}")
    print(f"Progress (sample): {tr('PROGRESS_GEN', gen=50, max_gen=100, fitness=0.9523, progress=50)}")

    # Turkish
    lang.set_language('TR')
    print("\n[TURKISH]")
    print(f"Pencere Başlığı:   {tr('WINDOW_TITLE')}")
    print(f"Şirket:            {tr('COMPANY_NAME')}")
    print(f"Başlat Düğmesi:    {tr('BTN_START')}")
    print(f"Tabaka Say. Grup:  {tr('GRP_PLY_COUNTS')}")
    print(f"İlerleme (örnek):  {tr('PROGRESS_GEN', gen=50, max_gen=100, fitness=0.9523, progress=50)}")
    print()


def demo_stylesheet_generation():
    """Show QSS stylesheet generation."""
    from ui.styles import get_stylesheet, get_header_style

    print("=" * 60)
    print("STYLESHEET SYSTEM")
    print("=" * 60)

    main_style = get_stylesheet()
    header_style = get_header_style()

    print(f"Main Stylesheet:   {len(main_style)} characters")
    print(f"Header Stylesheet: {len(header_style)} characters")
    print(f"Total Styling:     {len(main_style) + len(header_style)} characters")
    print()

    # Show a sample
    print("Sample QSS (first 300 chars):")
    print("-" * 60)
    print(main_style[:300] + "...")
    print()


def demo_available_languages():
    """List available languages."""
    from ui.i18n import LanguageManager

    print("=" * 60)
    print("AVAILABLE LANGUAGES")
    print("=" * 60)

    lang = LanguageManager()
    languages = lang.get_available_languages()

    for code, name in languages.items():
        print(f"{code:4s} → {name}")
    print()


def main():
    """Run all demos."""
    print("\n")
    print("╔" + "═" * 58 + "╗")
    print("║  TUSAŞ/BOEING DIGITAL COCKPIT - FEATURE DEMONSTRATION  ║")
    print("║              Phase 9: Styling & i18n                   ║")
    print("╚" + "═" * 58 + "╝")
    print()

    try:
        demo_color_palette()
        demo_available_languages()
        demo_translations()
        demo_stylesheet_generation()

        print("=" * 60)
        print("✅ ALL FEATURES VERIFIED SUCCESSFULLY")
        print("=" * 60)
        print()
        print("To launch the GUI:")
        print("  python main_gui.py")
        print()

    except Exception as e:
        print(f"❌ Error during demo: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
