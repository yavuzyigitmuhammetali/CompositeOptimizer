from __future__ import annotations

import os

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _build_request_payload():
    return {
        "panels": [],
        "locks": [],
        "rules": [],
        "drop_off": {},
        "solve": {"mode": "test", "top_n": 10, "random_seed": 1},
        "artifacts": {},
    }


@pytest.mark.smoke
def test_test_pipeline_dialog_dispatches_step_actions(qapp, monkeypatch):
    from PySide6.QtTest import QTest

    from sst.ui.dialogs.test_pipeline_dialog import TestPipelineDialog
    from sst.ui.test_pipeline.types import TestStepId

    dialog = TestPipelineDialog(request_builder=_build_request_payload)

    step_calls = []
    run_all_calls = []
    stop_calls = []

    monkeypatch.setattr(
        dialog._controller,
        "start_step",
        lambda step_id, depth_mode: step_calls.append((step_id, depth_mode)),
        raising=False,
    )
    monkeypatch.setattr(
        dialog._controller,
        "start_run_all",
        lambda depth_mode: run_all_calls.append(depth_mode),
        raising=False,
    )
    monkeypatch.setattr(
        dialog._controller,
        "stop",
        lambda *args, **kwargs: stop_calls.append(True),
        raising=False,
    )

    dialog.show()
    QTest.qWait(20)

    for step_id in (
        TestStepId.STATIC_CONSISTENCY,
        TestStepId.FEASIBILITY_PROBE,
        TestStepId.INFEASIBILITY_ANALYSIS,
        TestStepId.LAYOUT_ADVISOR,
        TestStepId.WEIGHT_ADVISOR,
    ):
        dialog._step_run_buttons[step_id].click()
        QTest.qWait(5)

    dialog._run_all_button.click()
    QTest.qWait(5)
    dialog._on_running_changed(True)
    QTest.qWait(5)
    dialog._stop_button.click()
    QTest.qWait(5)

    assert [step for step, _depth in step_calls] == [
        TestStepId.STATIC_CONSISTENCY,
        TestStepId.FEASIBILITY_PROBE,
        TestStepId.INFEASIBILITY_ANALYSIS,
        TestStepId.LAYOUT_ADVISOR,
        TestStepId.WEIGHT_ADVISOR,
    ]
    assert run_all_calls == ["FAST"]
    assert stop_calls == [True]

    dialog.close()


@pytest.mark.smoke
def test_test_pipeline_dialog_validation_override_selects_default_to_none_and_update_snapshot(
    qapp,
):
    from PySide6.QtTest import QTest

    from sst.ui.dialogs.test_pipeline_dialog import TestPipelineDialog

    dialog = TestPipelineDialog(request_builder=_build_request_payload)
    dialog.show()
    QTest.qWait(20)

    assert dialog._balance_override_combo.currentData() == "none"
    assert dialog._orientation_override_combo.currentData() == "none"

    dialog._balance_override_combo.setCurrentIndex(1)
    dialog._orientation_override_combo.setCurrentIndex(2)
    snapshot = dialog._collect_request_snapshot()

    assert snapshot is not None
    assert snapshot["test_lab_overrides"]["balance_mode"] == "soft"
    assert snapshot["test_lab_overrides"]["orientation_percentage_mode"] == "hard"
    assert dialog._controller._request["test_lab_overrides"]["balance_mode"] == "soft"
    assert (
        dialog._controller._request["test_lab_overrides"]["orientation_percentage_mode"]
        == "hard"
    )

    dialog._on_running_changed(True)
    QTest.qWait(5)
    assert not dialog._balance_override_combo.isEnabled()
    assert not dialog._orientation_override_combo.isEnabled()

    dialog._on_running_changed(False)
    QTest.qWait(5)
    assert dialog._balance_override_combo.isEnabled()
    assert dialog._orientation_override_combo.isEnabled()

    dialog.close()


@pytest.mark.smoke
def test_test_pipeline_dialog_layout_recommendation_shows_detail_and_applies_selected(
    qapp,
):
    from PySide6.QtTest import QTest

    from sst.ui.dialogs.test_pipeline_dialog import TestPipelineDialog

    applied = []

    dialog = TestPipelineDialog(
        request_builder=_build_request_payload,
        apply_layout_suggestion_handler=lambda item: applied.append(dict(item)) or True,
    )
    dialog.show()
    QTest.qWait(20)

    suggestion = {
        "panel_counts": [
            {"name": "P1", "count0": 5, "count90": 3, "count45": 2, "countm45": 2},
        ],
        "total_deviation": 2,
        "changed_panels": 1,
        "balance_ok": True,
        "orientation_ok": False,
        "validation_tier": "one_pass",
        "validation_messages": ["Orientation percentage default validation failed."],
        "summary": "Delta=2",
    }

    dialog._set_recommendations([suggestion])

    assert dialog._recommendation_mode == "layout"
    assert dialog._apply_recommendations_button.text() == "Apply Selected Counts"
    detail = dialog._recommendation_detail_text.toPlainText()
    assert "Balance: PASS" in detail
    assert "Orientation: FAIL" in detail
    assert "Orientation percentage default validation failed." in detail

    dialog._apply_recommendations_button.click()
    QTest.qWait(5)

    assert len(applied) == 1
    assert applied[0]["panel_counts"][0]["count0"] == 5

    dialog.close()


@pytest.mark.smoke
def test_test_pipeline_dialog_adapts_workspace_for_small_and_large_widths(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from sst.ui.dialogs.test_pipeline_dialog import TestPipelineDialog
    from sst.ui.test_pipeline.types import TestStepId

    dialog = TestPipelineDialog(request_builder=_build_request_payload)
    dialog.show()
    QTest.qWait(20)

    assert dialog._step_scroll_area is not None
    assert (
        dialog._step_scroll_area.verticalScrollBarPolicy()
        == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )

    dialog._set_focus_step(TestStepId.LAYOUT_ADVISOR)
    dialog.resize(860, 680)
    QTest.qWait(20)
    assert dialog._content_splitter.orientation() == Qt.Orientation.Vertical
    assert dialog._recommendations_splitter.orientation() == Qt.Orientation.Horizontal

    dialog.resize(1280, 720)
    QTest.qWait(20)
    assert dialog._content_splitter.orientation() == Qt.Orientation.Horizontal

    dialog._set_focus_step(TestStepId.STATIC_CONSISTENCY)
    dialog.resize(860, 680)
    QTest.qWait(20)
    assert not dialog._primary_stack.isVisible()

    dialog.close()


@pytest.mark.smoke
def test_test_pipeline_dialog_allows_card_navigation_and_log_toggle(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from sst.ui.dialogs.test_pipeline_dialog import TestPipelineDialog
    from sst.ui.test_pipeline.types import TestStepId

    dialog = TestPipelineDialog(request_builder=_build_request_payload)
    dialog.show()
    QTest.qWait(20)

    QTest.mouseClick(
        dialog._step_cards[TestStepId.WEIGHT_ADVISOR], Qt.MouseButton.LeftButton
    )
    QTest.qWait(5)
    assert dialog._focused_step == TestStepId.WEIGHT_ADVISOR

    assert dialog._log_group.isVisible()
    dialog._log_toggle_button.click()
    QTest.qWait(5)
    assert not dialog._log_group.isVisible()
    assert dialog._log_toggle_button.text() == "Show Log"

    dialog._log_toggle_button.click()
    QTest.qWait(5)
    assert dialog._log_group.isVisible()
    assert dialog._log_toggle_button.text() == "Hide Log"

    dialog.close()


@pytest.mark.smoke
def test_test_pipeline_dialog_can_disable_selected_analysis_rules(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.dialogs.test_pipeline_dialog import TestPipelineDialog

    disabled = []
    dialog = TestPipelineDialog(
        request_builder=_build_request_payload,
        disable_rules_handler=lambda rules: disabled.append(list(rules)) or True,
    )
    dialog.show()
    QTest.qWait(20)

    dialog._append_analysis_flow_row(
        combination="Disabling Symmetry resolves the infeasibility.",
        rules=["Symmetry"],
    )
    QTest.qWait(5)

    assert dialog._analysis_detail_text.toPlainText()
    assert dialog._disable_rules_button.isEnabled()

    dialog._disable_rules_button.click()
    QTest.qWait(5)

    assert disabled == [["Symmetry"]]

    dialog.close()
