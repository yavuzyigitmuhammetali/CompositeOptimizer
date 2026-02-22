from __future__ import annotations

import os

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _FakeWorkerClient:
    def start(self, *, job_id: str, request):
        return None

    def stop(self, *, job_id: str):
        return None


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.mark.smoke
def test_main_window_runtime_language_switch_updates_labels(qapp):
    from PySide6.QtTest import QTest

    from sst.ui.i18n import LANGUAGE_EN_US, LANGUAGE_TR_TR, get_translation_manager
    from sst.ui.main_window import MainWindow

    manager = get_translation_manager(qapp)
    manager.set_language(LANGUAGE_EN_US, persist=False)

    window = MainWindow(worker_client=_FakeWorkerClient(), translation_manager=manager)
    window.show()
    QTest.qWait(20)

    assert window._dev_mode_checkbox.text() == "Developer Mode"
    assert window._status_label.text().startswith("Status:")
    assert window._workflow_stepper is not None
    assert window._workflow_stepper._buttons[1].text().startswith("1 ")
    assert window._workflow_stepper._buttons[4].text().startswith("4 ")

    manager.set_language(LANGUAGE_TR_TR, persist=False)
    QTest.qWait(20)

    assert window._dev_mode_checkbox.text() == "Gelistirici Modu"
    assert window._status_label.text().startswith("Durum:")
    assert window._workflow_stepper._buttons[1].text().startswith("1 ")
    assert window._workflow_stepper._buttons[4].text().startswith("4 ")

    manager.set_language(LANGUAGE_EN_US, persist=False)
    QTest.qWait(20)

    assert window._dev_mode_checkbox.text() == "Developer Mode"
    assert window._status_label.text().startswith("Status:")
    assert window._workflow_stepper._buttons[1].text().startswith("1 ")
    assert window._workflow_stepper._buttons[4].text().startswith("4 ")

    window.close()
