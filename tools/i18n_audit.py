from __future__ import annotations

import ast
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
UI_ROOT = REPO_ROOT / "sst" / "ui"
TS_FILES = (
    REPO_ROOT / "i18n" / "sst_en_US.ts",
    REPO_ROOT / "i18n" / "sst_tr_TR.ts",
)
TURKISH_TS_FILE = REPO_ROOT / "i18n" / "sst_tr_TR.ts"

LITERAL_METHODS = {
    "QLabel",
    "QPushButton",
    "QGroupBox",
    "QCheckBox",
    "QRadioButton",
    "QAction",
    "setText",
    "setTitle",
    "setWindowTitle",
    "setToolTip",
    "addItem",
}
ALLOWED_LITERALS = {
    "?",
    "--",
    "100%",
    "0",
    "90",
    "+45",
    "-45",
    "DROP",
    "NULL",
    "OK",
    "WARN",
    "ERROR",
}
OPENABLE_UI_FILES = {
    "settings_dialog.py",
    "material_setup_dialog.py",
    "test_pipeline_dialog.py",
    "abd_report_dialog.py",
    "paint_grid_dialog.py",
    "basic_mode_panel.py",
    "help_hint.py",
}
TURKISH_ASCII_PATTERNS = (
    r"\bicin\b",
    r"\byuzey",
    r"\bsatir",
    r"\bdeger",
    r"\bdegil\b",
    r"\bcift",
    r"\bkurali\b",
    r"\bkalinlik",
    r"\bdagilim",
    r"\buretim",
    r"\bgorsel",
    r"\bdusuk\b",
    r"\byuksek\b",
    r"\bsirasi\b",
    r"\bdavranisi\b",
    r"\byakin\b",
    r"\bduz",
    r"\boge\b",
)
TURKISH_CHAR_RE = re.compile(r"[çğıöşüÇĞİÖŞÜ]")


def _iter_ts_messages(path: Path):
    tree = ET.parse(path)
    yield from tree.findall(".//message")


def _unfinished_entries() -> list[str]:
    issues: list[str] = []
    for path in TS_FILES:
        for message in _iter_ts_messages(path):
            source = (message.findtext("source") or "").strip()
            translation = message.find("translation")
            if translation is None:
                issues.append(f"{path.name}: missing <translation> for '{source}'")
                continue
            if translation.get("type") == "unfinished":
                issues.append(f"{path.name}: unfinished translation for '{source}'")
    return issues


def _hardcoded_ui_literals() -> list[str]:
    issues: list[str] = []
    for path in UI_ROOT.rglob("*.py"):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except Exception as exc:
            issues.append(f"{path.relative_to(REPO_ROOT)}: parse failed ({exc})")
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            func = node.func
            name = None
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                name = func.attr
            if name not in LITERAL_METHODS:
                continue
            first = node.args[0]
            if not isinstance(first, ast.Constant) or not isinstance(first.value, str):
                continue
            text = first.value.strip()
            if not text or text in ALLOWED_LITERALS:
                continue
            if not re.search(r"[A-Za-zÀ-ÿ]", text):
                continue
            issues.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: '{text}'")
    return issues


def _missing_retranslate() -> list[str]:
    issues: list[str] = []
    for path in UI_ROOT.rglob("*.py"):
        if path.name not in OPENABLE_UI_FILES:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except Exception as exc:
            issues.append(f"{path.relative_to(REPO_ROOT)}: parse failed ({exc})")
            continue
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            base_names = {
                getattr(base, "id", None) or getattr(base, "attr", None)
                for base in node.bases
            }
            if "QDialog" not in base_names:
                continue
            has_retranslate = any(
                isinstance(item, ast.FunctionDef) and item.name == "retranslate_ui"
                for item in node.body
            )
            if not has_retranslate:
                issues.append(
                    f"{path.relative_to(REPO_ROOT)}:{node.lineno}: {node.name}"
                )
    return issues


def _turkish_ascii_regressions() -> list[str]:
    issues: list[str] = []
    compiled = [
        re.compile(pattern, re.IGNORECASE) for pattern in TURKISH_ASCII_PATTERNS
    ]
    for message in _iter_ts_messages(TURKISH_TS_FILE):
        translation = (message.findtext("translation") or "").strip()
        if not translation or TURKISH_CHAR_RE.search(translation):
            continue
        if any(pattern.search(translation) for pattern in compiled):
            issues.append(
                f"{TURKISH_TS_FILE.relative_to(REPO_ROOT)}: '{translation[:120]}'"
            )

    report_values = _literal_assignments(
        REPO_ROOT / "sst" / "reporting" / "report_translations.py"
    )
    reporting_texts: list[tuple[str, str]] = []
    for key, value in report_values.get("UI_TRANSLATIONS", {}).get("tr", {}).items():
        reporting_texts.append((f"UI_TRANSLATIONS[{key}]", str(value)))
    for key, value in report_values.get("EXACT_TRANSLATIONS", {}).get("tr", {}).items():
        reporting_texts.append((f"EXACT_TRANSLATIONS[{key}]", str(value)))
    for idx, (_pattern, replacement) in enumerate(
        report_values.get("REGEX_TRANSLATIONS", {}).get("tr", []), start=1
    ):
        reporting_texts.append((f"REGEX_TRANSLATIONS[{idx}]", str(replacement)))

    rule_values = _literal_assignments(
        REPO_ROOT / "sst" / "reporting" / "rule_guidance.py"
    )
    for rule_id, payload in rule_values.get("_RULE_GUIDANCE", {}).get("tr", {}).items():
        if isinstance(payload, dict):
            for field, value in payload.items():
                reporting_texts.append(
                    (f"_RULE_GUIDANCE[{rule_id}][{field}]", str(value))
                )
    for rule_id, entries in (
        rule_values.get("_RULE_RECOMMENDATIONS", {}).get("tr", {}).items()
    ):
        for idx, value in enumerate(entries, start=1):
            reporting_texts.append(
                (f"_RULE_RECOMMENDATIONS[{rule_id}][{idx}]", str(value))
            )

    for label, text in reporting_texts:
        if not text or TURKISH_CHAR_RE.search(text):
            continue
        if any(pattern.search(text) for pattern in compiled):
            issues.append(f"{label}: '{text[:120]}'")
    return issues


def _literal_assignments(path: Path) -> dict[str, object]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict[str, object] = {}
    for node in tree.body:
        target_name = None
        value_node = None
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            target_name = node.targets[0].id
            value_node = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_name = node.target.id
            value_node = node.value
        if not target_name or value_node is None:
            continue
        try:
            out[target_name] = ast.literal_eval(value_node)
        except Exception:
            continue
    return out


def _print_section(title: str, items: list[str]) -> None:
    if not items:
        return
    print(f"{title} ({len(items)})")
    for item in items[:50]:
        print(f"  - {item}")
    if len(items) > 50:
        print(f"  ... {len(items) - 50} more")


def main() -> int:
    unfinished = _unfinished_entries()
    hardcoded = _hardcoded_ui_literals()
    missing_retranslate = _missing_retranslate()
    transliteration = _turkish_ascii_regressions()

    _print_section("Unfinished TS Entries", unfinished)
    _print_section("Suspicious Hardcoded UI Literals", hardcoded)
    _print_section("Openable Dialogs Missing retranslate_ui()", missing_retranslate)
    _print_section("Possible Turkish ASCII Regressions", transliteration)

    failed = bool(unfinished or hardcoded or missing_retranslate or transliteration)
    if not failed:
        print("i18n audit passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
