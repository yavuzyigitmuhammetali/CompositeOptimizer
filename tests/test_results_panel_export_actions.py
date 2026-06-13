from __future__ import annotations

import json
import os
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.mark.smoke
def test_results_panel_export_json_png_and_open_folder_for_selected_leaderboard_entry(
    qapp, monkeypatch, tmp_path: Path
):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    artifacts_dir = tmp_path / "artifacts_run"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    request_path = artifacts_dir / "request.json"
    request_path.write_text(json.dumps({"solve": {"mode": "live"}}), encoding="utf-8")

    entry = {
        "signature": "sig1",
        "soft_penalty_total": 10,
        "solution_id": 1,
        "run_id": 123,
        "seed": 7,
        "mode": "LIVE",
        "payload": {
            "run_id": 123,
            "seed": 7,
            "mode": "LIVE",
            "solution_id": 1,
            "panel_names": ["P1", "P2"],
            "symmetry_line": False,
            "grid": [["0", "DROP"]],
            "artifacts_dir": str(artifacts_dir),
            "request_path": str(request_path),
            "solution_dir": str(artifacts_dir / "solution_0001_does_not_exist"),
        },
        "soft_breakdown": {"RuleA": 10},
    }

    panel.update_leaderboard([entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)

    # Avoid modal dialogs in tests.
    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: None, raising=True
    )
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args, **kwargs: None, raising=True
    )

    out_json = tmp_path / "export.json"

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(out_json), ""),
        raising=True,
    )
    panel._on_export_json()
    assert out_json.exists()
    exported = json.loads(out_json.read_text(encoding="utf-8"))
    assert exported["solution"]["signature"] == "sig1"
    assert exported["request"]["solve"]["mode"] == "live"

    out_png = tmp_path / "export.png"
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(out_png), ""),
        raising=True,
    )
    panel._on_export_png()
    assert out_png.exists()
    assert out_png.stat().st_size > 0

    # Open folder should attempt to open the artifacts folder (solution_dir doesn't exist).
    open_calls = []
    import subprocess

    monkeypatch.setattr(
        subprocess, "run", lambda args, **kwargs: open_calls.append(args), raising=True
    )
    if hasattr(os, "startfile"):
        monkeypatch.setattr(
            os,
            "startfile",
            lambda path: open_calls.append(["startfile", path]),
            raising=False,
        )

    panel._on_open_folder()
    assert open_calls, "Expected an OS open call"
    assert str(artifacts_dir) in " ".join(str(x) for x in open_calls[0])


@pytest.mark.smoke
def test_results_panel_uses_panel_headers_with_ply_counts_for_grid_and_png_export(
    qapp, monkeypatch, tmp_path: Path
):
    import importlib

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    monkeypatch.setattr(
        panel,
        "_render_streaming_pixmap",
        lambda **kwargs: None,
        raising=True,
    )
    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: None, raising=True
    )
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args, **kwargs: None, raising=True
    )

    entry = {
        "signature": "sig-header",
        "soft_penalty_total": 4,
        "solution_id": 9,
        "payload": {
            "run_id": 77,
            "solution_id": 9,
            "panel_names": ["P1", "P2"],
            "symmetry_line": False,
            "grid": [
                ["0", "DROP"],
                ["90", "+45"],
                ["DROP", "90"],
                ["DROP", "0"],
            ],
        },
    }

    panel.update_leaderboard([entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)

    assert panel._grid_table.horizontalHeaderItem(0).text() == "2 PLY\n(P1)"
    assert panel._grid_table.horizontalHeaderItem(1).text() == "3 PLY\n(P2)"

    captured: dict[str, object] = {}
    out_png = tmp_path / "header_export.png"
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(out_png), ""),
        raising=True,
    )

    def _fake_render_sst(*, panels, grid, symmetry_line, title, output_path):
        captured["panels"] = list(panels)
        captured["grid"] = [list(row) for row in grid]
        Path(output_path).write_bytes(b"png")

    render_module = importlib.import_module("sst.visualization.render_sst")
    monkeypatch.setattr(render_module, "render_sst", _fake_render_sst, raising=True)

    panel._on_export_png()

    assert captured["panels"] == ["2 PLY\n(P1)", "3 PLY\n(P2)"]
    assert out_png.exists()


@pytest.mark.smoke
def test_results_panel_exports_selected_leaderboard_entry_to_excel(
    qapp, monkeypatch, tmp_path: Path
):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from sst.ui.panels.results_panel import ResultsPanel

    panel = ResultsPanel()
    panel.show()
    QTest.qWait(10)

    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: None, raising=True
    )
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args, **kwargs: None, raising=True
    )

    entry = {
        "signature": "sig-excel",
        "soft_penalty_total": 10,
        "solution_id": 5,
        "run_id": 123,
        "seed": 9,
        "mode": "LIVE",
        "found_elapsed_ms": 1500,
        "status": "FEASIBLE",
        "payload": {
            "run_id": 123,
            "seed": 9,
            "mode": "LIVE",
            "solution_id": 5,
            "panel_names": ["P1", "P2"],
            "symmetry_line": False,
            "grid": [
                ["0", "DROP"],
                ["90", "+45"],
                ["-45", "90"],
                ["DROP", "0"],
            ],
            "rule_report": {"RuleA": {"penalty": 10, "count": 2}},
        },
        "soft_breakdown": {"RuleA": 10},
    }

    panel.update_leaderboard([entry])
    QTest.qWait(10)
    panel._leaderboard_table.selectRow(0)
    QTest.qWait(10)

    out_xlsx = tmp_path / "export.xlsx"
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(out_xlsx), ""),
        raising=True,
    )

    panel._on_export_excel()

    assert out_xlsx.exists()
    with zipfile.ZipFile(out_xlsx) as archive:
        names = set(archive.namelist())
        assert "xl/workbook.xml" in names
        assert "xl/worksheets/sheet1.xml" in names
        assert "xl/worksheets/sheet2.xml" in names
        assert "xl/worksheets/sheet3.xml" in names

        workbook_xml = archive.read("xl/workbook.xml").decode("utf-8")
        assert 'name="Summary"' in workbook_xml
        assert 'name="Grid"' in workbook_xml
        assert 'name="Rule Penalties"' in workbook_xml

        ns = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        styles_root = ET.fromstring(archive.read("xl/styles.xml"))
        fills = styles_root.find("a:fills", ns)
        assert fills is not None
        fill_rgb_by_id: list[str | None] = []
        for fill in fills.findall("a:fill", ns):
            pattern_fill = fill.find("a:patternFill", ns)
            fg_color = (
                pattern_fill.find("a:fgColor", ns) if pattern_fill is not None else None
            )
            fill_rgb_by_id.append(
                fg_color.attrib.get("rgb") if fg_color is not None else None
            )

        cell_xfs = styles_root.find("a:cellXfs", ns)
        assert cell_xfs is not None
        fill_id_by_style = [
            int(xf.attrib.get("fillId", "0")) for xf in cell_xfs.findall("a:xf", ns)
        ]

        grid_xml = archive.read("xl/worksheets/sheet2.xml").decode("utf-8")
        assert "3 PLY" in grid_xml
        assert "(P1)" in grid_xml
        assert "3 PLY" in grid_xml
        assert "(P2)" in grid_xml
        assert 'ySplit="1"' in grid_xml
        grid_root = ET.fromstring(grid_xml)
        cell_map = {
            cell.attrib["r"]: cell
            for cell in grid_root.findall(".//a:c", ns)
            if "r" in cell.attrib
        }

        def _fill_rgb(cell_ref: str) -> str | None:
            style_id = int(cell_map[cell_ref].attrib.get("s", "0"))
            fill_id = fill_id_by_style[style_id]
            return fill_rgb_by_id[fill_id]

        assert _fill_rgb("B2") == "FFE53935"
        assert _fill_rgb("C2") == "FFF5F5F5"
        assert _fill_rgb("B3") == "FF90CAF9"
        assert _fill_rgb("C3") == "FFF2C84B"
        assert _fill_rgb("B4") == "FF43A047"

        penalties_xml = archive.read("xl/worksheets/sheet3.xml").decode("utf-8")
        assert "RuleA" in penalties_xml
        assert ">10<" in penalties_xml
