from __future__ import annotations

import sys


def test_worker_launch_command_source(monkeypatch):
    from sst.ui.main_window import MainWindow

    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setattr(sys, "executable", "/usr/bin/python3")

    program, args = MainWindow._worker_launch_command()

    assert program == "/usr/bin/python3"
    assert args == ["-m", "sst.worker_main"]


def test_worker_launch_command_frozen(monkeypatch):
    from sst.ui.main_window import MainWindow

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        sys,
        "executable",
        "/Applications/SST Composite Optimizer.app/Contents/MacOS/SST Composite Optimizer",
    )

    program, args = MainWindow._worker_launch_command()

    assert (
        program
        == "/Applications/SST Composite Optimizer.app/Contents/MacOS/SST Composite Optimizer"
    )
    assert args == ["--sst-worker"]
