from __future__ import annotations

import json
import sys

import pytest


pytestmark = pytest.mark.unit


def test_render_downloads_site_preserves_versions_and_latest(tmp_path, monkeypatch):
    from tools import render_downloads_site

    versions = {
        "latest": "1.2.1",
        "versions": [
            {
                "version": "1.2.1",
                "notes": (
                    "Previous stable\n\n"
                    "- Keeps the original updater flow.\n"
                    "- Preserves manual rollback support."
                ),
                "release_url": "https://example.test/releases/v1.2.1",
                "downloads": {
                    "macos-arm64": {
                        "url": "https://example.test/old.zip",
                        "sha256": "oldhash",
                    }
                },
            }
        ],
    }
    (tmp_path / "versions.json").write_text(json.dumps(versions), encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "render_downloads_site.py",
            "--out-dir",
            str(tmp_path),
            "--version",
            "1.2.6",
            "--download-url",
            "https://example.test/new.zip",
            "--release-url",
            "https://example.test/releases/v1.2.6",
            "--sha256",
            "newhash",
            "--platform",
            "windows-x64",
            "--notes",
            "Latest stable release",
            "--pages-base-url",
            "https://example.test/downloads",
        ],
    )

    assert render_downloads_site.main() == 0

    rendered_versions = json.loads((tmp_path / "versions.json").read_text())
    latest_manifest = json.loads(
        (tmp_path / "updates" / "windows-x64.json").read_text()
    )
    html = (tmp_path / "index.html").read_text(encoding="utf-8")

    assert rendered_versions["latest"] == "1.2.6"
    assert [item["version"] for item in rendered_versions["versions"]] == [
        "1.2.6",
        "1.2.1",
    ]
    assert rendered_versions["versions"][0]["downloads"] == {
        "windows-x64": {
            "url": "https://example.test/new.zip",
            "sha256": "newhash",
        }
    }
    assert rendered_versions["versions"][1]["downloads"] == {
        "macos-arm64": {
            "url": "https://example.test/old.zip",
            "sha256": "oldhash",
        }
    }
    assert latest_manifest["download_url"] == "https://example.test/new.zip"
    assert latest_manifest["all_versions_url"] == "https://example.test/downloads/"
    assert '<table class="downloads-table">' in html
    assert 'data-label="macOS arm64"' in html
    assert "@media (max-width: 760px)" in html
    assert "Windows x64" in html
    assert "Linux x64" in html
    assert "Previous stable" in html
    assert "Read details" in html
    assert 'tr data-version="1.2.6"' in html
    assert "newer-than-current" in html
    assert "URLSearchParams(window.location.search)" in html
    assert "Open Anyway / Yine de Aç" in html


def test_render_downloads_site_merges_multiple_platforms_for_same_version(
    tmp_path, monkeypatch
):
    from tools import render_downloads_site

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "render_downloads_site.py",
            "--out-dir",
            str(tmp_path),
            "--version",
            "1.2.6",
            "--platform",
            "macos-arm64",
            "--download-url",
            "https://example.test/mac.zip",
            "--release-url",
            "https://example.test/releases/v1.2.6",
            "--sha256",
            "machash",
            "--notes",
            "Desktop release",
        ],
    )
    assert render_downloads_site.main() == 0

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "render_downloads_site.py",
            "--out-dir",
            str(tmp_path),
            "--version",
            "1.2.6",
            "--platform",
            "windows-x64",
            "--download-url",
            "https://example.test/win.zip",
            "--release-url",
            "https://example.test/releases/v1.2.6",
            "--sha256",
            "winhash",
            "--notes",
            "Desktop release",
        ],
    )
    assert render_downloads_site.main() == 0

    rendered_versions = json.loads((tmp_path / "versions.json").read_text())
    macos_manifest = json.loads((tmp_path / "updates" / "macos-arm64.json").read_text())
    windows_manifest = json.loads(
        (tmp_path / "updates" / "windows-x64.json").read_text()
    )
    downloads = rendered_versions["versions"][0]["downloads"]

    assert downloads["macos-arm64"]["url"] == "https://example.test/mac.zip"
    assert downloads["windows-x64"]["url"] == "https://example.test/win.zip"
    assert macos_manifest["download_url"] == "https://example.test/mac.zip"
    assert windows_manifest["download_url"] == "https://example.test/win.zip"
