from __future__ import annotations

import os

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _FakeWorkerClient:
    def start(self, *, job_id: str, request):
        return None

    def stop(self, *, job_id: str):
        return None


def _setting_value(settings, key: str, *args, **kwargs):
    settings.sync()
    return settings.value(key, *args, **kwargs)


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    from sst.version import APP_NAME, APP_VERSION

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Turkish Aerospace Industries - TUSAŞ")
    app.setApplicationVersion(APP_VERSION)
    return app


@pytest.mark.smoke
def test_settings_menu_toggles_developer_mode_and_console(qapp):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    settings = QSettings()
    old_dev = settings.value("ui/developer_mode", None)
    old_console = settings.value("ui/console_visible", None)
    try:
        settings.setValue("ui/developer_mode", False)
        settings.setValue("ui/console_visible", True)

        window = MainWindow(worker_client=_FakeWorkerClient())
        window.show()
        QTest.qWait(20)

        assert not window._dev_mode_enabled
        window._developer_mode_action.setChecked(True)
        QTest.qWait(20)
        assert window._dev_mode_enabled
        assert not hasattr(window, "_stop_button")

        window._developer_mode_action.setChecked(False)
        QTest.qWait(20)
        assert not window._dev_mode_enabled
        assert not hasattr(window, "_stop_button")

        assert window._log_dock.isVisible()
        window._console_visible_action.setChecked(False)
        QTest.qWait(20)
        assert not window._log_dock.isVisible()

        window._console_visible_action.setChecked(True)
        QTest.qWait(20)
        assert window._log_dock.isVisible()

        window.close()
    finally:
        if old_dev is None:
            settings.remove("ui/developer_mode")
        else:
            settings.setValue("ui/developer_mode", old_dev)
        if old_console is None:
            settings.remove("ui/console_visible")
        else:
            settings.setValue("ui/console_visible", old_console)


@pytest.mark.smoke
def test_help_menu_exposes_update_check_action(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    help_actions = [action.text() for action in window._help_menu.actions()]
    assert any("Check for Updates" in text for text in help_actions)

    window.close()


@pytest.mark.smoke
def test_header_info_button_exposes_app_info_and_update_check(qapp, monkeypatch):
    from PySide6.QtWidgets import QLabel, QPushButton
    from PySide6.QtTest import QTest

    from sst.version import APP_VERSION, update_manifest_url
    from sst.ui.update_checker import current_update_platform
    from sst.ui.main_window import MainWindow

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    assert window._header_info_button.isVisible()
    assert window._header_info_button.text() == "Info"
    assert window._header_info_button.objectName() == "headerInfoButton"

    class _FakeDialog:
        exec_called = False

        def exec(self):
            self.exec_called = True
            return 0

    fake_dialog = _FakeDialog()
    monkeypatch.setattr(window, "_create_application_info_dialog", lambda: fake_dialog)
    window._header_info_button.click()
    QTest.qWait(20)
    assert fake_dialog.exec_called

    monkeypatch.undo()
    update_checks: list[bool] = []
    opened_urls: list[str] = []
    monkeypatch.setattr(
        window,
        "_start_update_check",
        lambda *, manual: update_checks.append(bool(manual)),
    )
    monkeypatch.setattr(window, "_open_update_url", opened_urls.append)

    dialog = window._create_application_info_dialog()
    labels = [label.text() for label in dialog.findChildren(QLabel)]
    assert APP_VERSION in labels
    assert update_manifest_url(current_update_platform()) in labels
    assert any(f"current={APP_VERSION}" in label for label in labels)
    assert "Application developer" in labels
    assert "Muhammet Ali YAVUZYİĞİT" in labels
    assert "Testing and documentation" in labels
    assert "Elife Nur KARŞIN" in labels

    all_versions_button = next(
        button
        for button in dialog.findChildren(QPushButton)
        if button.text() == "All Versions"
    )
    all_versions_button.click()
    assert opened_urls == [
        f"https://yavuzyigitmuhammetali.github.io/CompositeOptimizer-downloads/?"
        f"current={APP_VERSION}&platform={current_update_platform()}"
    ]

    dialog = window._create_application_info_dialog()
    update_button = next(
        button
        for button in dialog.findChildren(QPushButton)
        if "Check for Updates" in button.text()
    )
    update_button.click()
    assert update_checks == [True]

    dialog.close()
    window.close()


@pytest.mark.smoke
def test_header_info_dialog_uses_active_language(qapp):
    from PySide6.QtWidgets import QLabel, QPushButton
    from PySide6.QtTest import QTest

    from sst.ui.i18n import LANGUAGE_EN_US, LANGUAGE_TR_TR, get_translation_manager
    from sst.ui.main_window import MainWindow

    manager = get_translation_manager(qapp)
    manager.set_language(LANGUAGE_TR_TR, persist=False)
    try:
        window = MainWindow(
            worker_client=_FakeWorkerClient(), translation_manager=manager
        )
        window.show()
        QTest.qWait(20)

        assert window._header_info_button.text() == "Bilgi"

        dialog = window._create_application_info_dialog()
        labels = [label.text() for label in dialog.findChildren(QLabel)]
        assert "Uygulama geliştirici" in labels
        assert "Test ve dökümantasyon" in labels

        buttons = [button.text() for button in dialog.findChildren(QPushButton)]
        assert "Güncellemeleri Kontrol Et..." in buttons
        assert "Tüm Sürümler" in buttons

        dialog.close()
        window.close()
    finally:
        manager.set_language(LANGUAGE_EN_US, persist=False)


@pytest.mark.smoke
def test_missing_update_manifest_opens_channel_unavailable_flow(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow
    from sst.ui.update_checker import UpdateCheckResult

    window = MainWindow(worker_client=_FakeWorkerClient())
    window.show()
    QTest.qWait(20)

    shown_platforms: list[str] = []
    monkeypatch.setattr(
        window,
        "_show_update_channel_unavailable",
        lambda platform_key: shown_platforms.append(platform_key),
    )

    window._on_update_check_finished(
        UpdateCheckResult(
            current_version="1.0.4",
            platform_key="windows-x64",
            update_available=False,
            manifest_missing=True,
        ),
        True,
    )

    assert shown_platforms == ["windows-x64"]

    shown_platforms.clear()
    window._on_update_check_finished(
        UpdateCheckResult(
            current_version="1.0.4",
            platform_key="windows-x64",
            update_available=False,
            manifest_missing=True,
        ),
        False,
    )

    assert shown_platforms == []

    window.close()


@pytest.mark.smoke
def test_settings_menu_rule_weight_max_defaults_to_1000_and_is_adjustable(
    qapp, monkeypatch
):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow
    from sst.ui.panels.rule_panel import DEFAULT_RULE_WEIGHT_MAX

    settings = QSettings()
    old_rule_weight_max = settings.value("ui/rule_weight_max", None)
    try:
        settings.remove("ui/rule_weight_max")
        settings.sync()

        window = MainWindow(worker_client=_FakeWorkerClient())
        window.show()
        QTest.qWait(20)

        assert window._rule_weight_max == DEFAULT_RULE_WEIGHT_MAX
        assert window._rule_panel.rule_weight_max() == DEFAULT_RULE_WEIGHT_MAX
        assert str(DEFAULT_RULE_WEIGHT_MAX) in window._rule_weight_max_action.text()

        monkeypatch.setattr(
            "sst.ui.main_window.QInputDialog.getInt",
            lambda *args, **kwargs: (4321, True),
        )
        window._rule_weight_max_action.trigger()
        QTest.qWait(20)

        assert window._rule_weight_max == 4321
        assert window._rule_panel.rule_weight_max() == 4321
        assert _setting_value(window._settings, "ui/rule_weight_max", type=int) == 4321
        assert "4321" in window._rule_weight_max_action.text()

        window.close()
    finally:
        if old_rule_weight_max is None:
            settings.remove("ui/rule_weight_max")
        else:
            settings.setValue("ui/rule_weight_max", old_rule_weight_max)


@pytest.mark.smoke
def test_settings_menu_top_n_defaults_to_20_when_missing(qapp):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest

    from sst.ui.main_window import DEFAULT_GLOBAL_TOP_N, MainWindow

    settings = QSettings()
    old_top_n = settings.value("solve/top_n", None)
    try:
        settings.remove("solve/top_n")

        window = MainWindow(worker_client=_FakeWorkerClient())
        window.show()
        QTest.qWait(20)

        assert window._global_top_n == DEFAULT_GLOBAL_TOP_N
        assert window._solve_mode_panel.global_top_n() == DEFAULT_GLOBAL_TOP_N

        window.close()
    finally:
        if old_top_n is None:
            settings.remove("solve/top_n")
        else:
            settings.setValue("solve/top_n", old_top_n)


@pytest.mark.smoke
def test_solve_tab_last_config_is_restored_across_reopen(qapp):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow, SOLVE_LAST_CONFIG_SETTINGS_KEY

    settings = QSettings()
    old_top_n = settings.value("solve/top_n", None)
    old_last_solve_cfg = settings.value(SOLVE_LAST_CONFIG_SETTINGS_KEY, None)
    try:
        settings.setValue("solve/top_n", 20)
        settings.remove(SOLVE_LAST_CONFIG_SETTINGS_KEY)
        settings.sync()

        window = MainWindow(worker_client=_FakeWorkerClient())
        window.show()
        QTest.qWait(20)

        panel = window._solve_mode_panel
        workers_target = max(1, min(2, int(panel._workers_spin.maximum())))
        panel._live_diversified_radio.click()
        panel._seed_spin.setValue(1234)
        panel._workers_spin.setValue(workers_target)
        panel._deterministic_check.setChecked(False)
        panel._div_auto_next_time_base.setValue(17)
        panel._div_auto_next_time_step.setValue(4)
        panel._div_auto_next_time_max.setValue(81)
        panel._div_auto_next_penalty_base.setValue(11)
        panel._div_auto_next_penalty_step.setValue(3)
        panel._div_auto_next_penalty_max.setValue(77)
        window._persist_solve_config_to_settings()
        window.close()

        reloaded = MainWindow(worker_client=_FakeWorkerClient())
        reloaded.show()
        QTest.qWait(20)
        cfg = reloaded._solve_mode_panel.get_solve_config()
        assert cfg["mode"] == "live_diversified"
        assert cfg["random_seed"] == 1234
        assert cfg["num_search_workers"] == workers_target
        assert cfg["auto_next_time_base_sec"] == 17
        assert cfg["auto_next_time_step_sec"] == 4
        assert cfg["auto_next_time_max_sec"] == 81
        assert cfg["auto_next_penalty_base"] == 11
        assert cfg["auto_next_penalty_step"] == 3
        assert cfg["auto_next_penalty_max"] == 77
        reloaded.close()
    finally:
        if old_top_n is None:
            settings.remove("solve/top_n")
        else:
            settings.setValue("solve/top_n", old_top_n)
        if old_last_solve_cfg is None:
            settings.remove(SOLVE_LAST_CONFIG_SETTINGS_KEY)
        else:
            settings.setValue(SOLVE_LAST_CONFIG_SETTINGS_KEY, old_last_solve_cfg)


@pytest.mark.smoke
def test_settings_menu_open_dialog_action_applies_preferences(qapp, monkeypatch):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog

    from sst.ui.dialogs.settings_dialog import SettingsDialogValues
    from sst.ui.i18n import LANGUAGE_EN_US, LANGUAGE_TR_TR, get_translation_manager
    from sst.ui.main_window import MainWindow
    from sst.ui.theme import THEME_LIGHT, THEME_OBSIDIAN

    settings = QSettings()
    old_dev = settings.value("ui/developer_mode", None)
    old_console = settings.value("ui/console_visible", None)
    old_theme = settings.value("ui/theme", None)
    old_rule_weight_max = settings.value("ui/rule_weight_max", None)
    old_language = settings.value("ui/language", None)
    old_top_n = settings.value("solve/top_n", None)
    try:
        settings.setValue("ui/developer_mode", False)
        settings.setValue("ui/console_visible", True)
        settings.setValue("ui/theme", THEME_LIGHT)
        settings.setValue("ui/rule_weight_max", 1000)
        settings.setValue("ui/language", LANGUAGE_EN_US)
        settings.setValue("solve/top_n", 20)
        settings.sync()

        manager = get_translation_manager(qapp)
        manager.set_language(LANGUAGE_EN_US, persist=False)

        window = MainWindow(
            worker_client=_FakeWorkerClient(), translation_manager=manager
        )
        window.show()
        QTest.qWait(20)
        assert window._header_settings_button.isVisible()

        class _FakeDialog:
            def exec(self):
                return QDialog.DialogCode.Accepted

            def settings_values(self):
                return SettingsDialogValues(
                    developer_mode=True,
                    console_visible=False,
                    theme_id=THEME_OBSIDIAN,
                    language_code=LANGUAGE_TR_TR,
                    rule_weight_max=4321,
                    top_n=37,
                )

        monkeypatch.setattr(window, "_create_settings_dialog", lambda: _FakeDialog())
        window._header_settings_button.click()
        QTest.qWait(20)

        assert window._dev_mode_enabled
        assert not window._log_dock.isVisible()
        assert window._current_theme == THEME_OBSIDIAN
        assert window._rule_weight_max == 4321
        assert window._rule_panel.rule_weight_max() == 4321
        assert window._global_top_n == 37
        assert window._solve_mode_panel.global_top_n() == 37
        assert manager.current_language() == LANGUAGE_TR_TR

        assert _setting_value(window._settings, "ui/developer_mode", type=bool) is True
        assert (
            _setting_value(window._settings, "ui/console_visible", type=bool) is False
        )
        assert _setting_value(window._settings, "ui/theme") == THEME_OBSIDIAN
        assert _setting_value(window._settings, "ui/rule_weight_max", type=int) == 4321
        assert _setting_value(window._settings, "solve/top_n", type=int) == 37

        window.close()
    finally:
        if old_dev is None:
            settings.remove("ui/developer_mode")
        else:
            settings.setValue("ui/developer_mode", old_dev)
        if old_console is None:
            settings.remove("ui/console_visible")
        else:
            settings.setValue("ui/console_visible", old_console)
        if old_theme is None:
            settings.remove("ui/theme")
        else:
            settings.setValue("ui/theme", old_theme)
        if old_rule_weight_max is None:
            settings.remove("ui/rule_weight_max")
        else:
            settings.setValue("ui/rule_weight_max", old_rule_weight_max)
        if old_language is None:
            settings.remove("ui/language")
        else:
            settings.setValue("ui/language", old_language)
        if old_top_n is None:
            settings.remove("solve/top_n")
        else:
            settings.setValue("solve/top_n", old_top_n)
        manager = get_translation_manager(qapp)
        manager.set_language(LANGUAGE_EN_US, persist=False)


@pytest.mark.smoke
def test_settings_menu_theme_selection_applies_runtime_stylesheet(qapp):
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QPalette
    from PySide6.QtTest import QTest

    from sst.ui.main_window import MainWindow
    from sst.ui.theme import (
        THEME_EMBER,
        THEME_LIGHT,
        THEME_NIGHT,
        THEME_OBSIDIAN,
        available_theme_ids,
        tokens_for_theme,
    )

    settings = QSettings()
    old_theme = settings.value("ui/theme", None)
    try:
        settings.setValue("ui/theme", THEME_LIGHT)

        window = MainWindow(worker_client=_FakeWorkerClient())
        window.show()
        QTest.qWait(20)

        assert window._current_theme == THEME_LIGHT
        assert set(window._theme_actions.keys()) == set(available_theme_ids())
        assert qapp.palette().color(QPalette.ColorRole.Window).name().lower() == (
            tokens_for_theme(THEME_LIGHT).colors.background.lower()
        )

        window._theme_actions[THEME_OBSIDIAN].setChecked(True)
        QTest.qWait(20)
        assert window._current_theme == THEME_OBSIDIAN
        assert "#0b1220" in qapp.styleSheet()
        assert qapp.palette().color(QPalette.ColorRole.Window).name().lower() == (
            tokens_for_theme(THEME_OBSIDIAN).colors.background.lower()
        )

        window._theme_actions[THEME_EMBER].setChecked(True)
        QTest.qWait(20)
        assert window._current_theme == THEME_EMBER
        assert "#1b1511" in qapp.styleSheet()
        assert qapp.palette().color(QPalette.ColorRole.Window).name().lower() == (
            tokens_for_theme(THEME_EMBER).colors.background.lower()
        )

        window._theme_actions[THEME_NIGHT].setChecked(True)
        QTest.qWait(20)
        assert window._current_theme == THEME_NIGHT
        assert "#111827" in qapp.styleSheet()
        assert qapp.palette().color(QPalette.ColorRole.Window).name().lower() == (
            tokens_for_theme(THEME_NIGHT).colors.background.lower()
        )

        window._theme_actions[THEME_LIGHT].setChecked(True)
        QTest.qWait(20)
        assert window._current_theme == THEME_LIGHT
        assert "#f3f5f9" in qapp.styleSheet()
        assert qapp.palette().color(QPalette.ColorRole.Window).name().lower() == (
            tokens_for_theme(THEME_LIGHT).colors.background.lower()
        )

        window.close()
    finally:
        if old_theme is None:
            settings.remove("ui/theme")
        else:
            settings.setValue("ui/theme", old_theme)


@pytest.mark.smoke
def test_night_theme_styles_explicit_input_surfaces_and_borders():
    from PySide6.QtGui import QPalette

    from sst.ui.theme import (
        THEME_NIGHT,
        build_palette,
        build_stylesheet,
        tokens_for_theme,
    )

    stylesheet = build_stylesheet(THEME_NIGHT)
    tokens = tokens_for_theme(THEME_NIGHT)
    palette = build_palette(THEME_NIGHT)

    assert (
        "QAbstractSpinBox, QComboBox, QLineEdit, QTextEdit, QPlainTextEdit"
        in stylesheet
    )
    assert "QTableWidget, QListWidget" in stylesheet
    assert "QWidget {\n    color:" in stylesheet
    assert "QWidget#centralRoot" in stylesheet
    assert "QGroupBox::indicator" in stylesheet
    assert "QGroupBox::indicator:checked" in stylesheet
    assert "QComboBox::drop-down" in stylesheet
    assert "QComboBox::down-arrow" in stylesheet
    assert "QAbstractSpinBox::up-button, QAbstractSpinBox::down-button" in stylesheet
    assert "QAbstractSpinBox::up-arrow" in stylesheet
    assert "QAbstractSpinBox::down-arrow" in stylesheet
    assert 'image: url("' in stylesheet
    assert ".svg" in stylesheet
    assert "file:" not in stylesheet
    assert "QComboBox QAbstractItemView" in stylesheet
    assert "QCheckBox::indicator, QRadioButton::indicator" in stylesheet
    assert (
        "QCheckBox::indicator:checked, QCheckBox::indicator:indeterminate, QRadioButton::indicator:checked"
        in stylesheet
    )
    assert "QScrollBar:vertical" in stylesheet
    assert "QScrollBar:horizontal" in stylesheet
    assert "QScrollBar::handle:vertical:pressed" in stylesheet
    assert "QDialog#contextHelpDialog" in stylesheet
    assert 'QLabel[helpTitle="true"]' in stylesheet
    assert "image: none;" in stylesheet
    assert "background-color: transparent;" in stylesheet
    assert f"alternate-background-color: {tokens.colors.surface_alt};" in stylesheet
    assert f"border: 1px solid {tokens.colors.border_strong};" in stylesheet
    assert f"border: 1px solid {tokens.colors.accent};" in stylesheet

    assert (
        palette.color(QPalette.ColorRole.Window).name().lower()
        == tokens.colors.background.lower()
    )
    assert (
        palette.color(QPalette.ColorRole.Base).name().lower()
        == tokens.colors.surface.lower()
    )
    assert palette.color(QPalette.ColorRole.AlternateBase).name().lower() == (
        tokens.colors.surface_alt.lower()
    )


def test_settings_dialog_exposes_light_and_dark_theme_choices(qapp):
    from sst.ui.dialogs.settings_dialog import SettingsDialog
    from sst.ui.i18n import LANGUAGE_EN_US
    from sst.ui.theme import THEME_LIGHT, THEME_NIGHT

    dialog = SettingsDialog(
        theme_options=[(THEME_LIGHT, "Light"), (THEME_NIGHT, "Night")],
        language_options=[(LANGUAGE_EN_US, "English")],
        current_theme=THEME_LIGHT,
        current_language=LANGUAGE_EN_US,
        developer_mode=False,
        console_visible=True,
        rule_weight_max=1000,
        top_n=20,
    )

    theme_values = {
        str(dialog._theme_combo.itemData(index))
        for index in range(dialog._theme_combo.count())
    }
    assert THEME_LIGHT in theme_values
    assert THEME_NIGHT in theme_values
