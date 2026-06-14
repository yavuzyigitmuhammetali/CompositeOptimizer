from __future__ import annotations

import json
import tomllib
import urllib.error

import pytest


pytestmark = pytest.mark.unit


def test_app_version_matches_pyproject():
    from sst.version import APP_VERSION

    with open("pyproject.toml", "rb") as handle:
        pyproject = tomllib.load(handle)

    assert pyproject["project"]["version"] == APP_VERSION


def test_update_checker_detects_newer_manifest(tmp_path):
    from sst.ui.update_checker import check_for_update

    manifest = tmp_path / "macos-arm64.json"
    manifest.write_text(
        json.dumps(
            {
                "version": "1.2.6",
                "release_url": "https://example.test/releases/v1.2.6",
                "download_url": "https://example.test/app.zip",
                "sha256": "abc123",
                "notes": "Latest stable release",
                "all_versions_url": "https://example.test/",
            }
        ),
        encoding="utf-8",
    )

    result = check_for_update(
        current_version="1.2.1",
        manifest_url=manifest.as_uri(),
        platform_key="macos-arm64",
    )

    assert result.error == ""
    assert result.update_available is True
    assert result.info is not None
    assert result.info.version == "1.2.6"
    assert result.info.download_url == "https://example.test/app.zip"


def test_update_checker_treats_equal_version_as_current(tmp_path):
    from sst.ui.update_checker import check_for_update

    manifest = tmp_path / "macos-arm64.json"
    manifest.write_text(
        json.dumps(
            {
                "version": "v1.2.6",
                "release_url": "https://example.test/releases/v1.2.6",
                "download_url": "https://example.test/app.zip",
            }
        ),
        encoding="utf-8",
    )

    result = check_for_update(
        current_version="1.2.6",
        manifest_url=manifest.as_uri(),
        platform_key="macos-arm64",
    )

    assert result.error == ""
    assert result.update_available is False


def test_update_checker_reports_invalid_manifest(tmp_path):
    from sst.ui.update_checker import check_for_update

    manifest = tmp_path / "macos-arm64.json"
    manifest.write_text("{not json", encoding="utf-8")

    result = check_for_update(
        current_version="1.0.1",
        manifest_url=manifest.as_uri(),
        platform_key="macos-arm64",
    )

    assert result.update_available is False
    assert "not valid JSON" in result.error


def test_update_checker_uses_platform_manifest_when_url_not_provided(monkeypatch):
    from sst.ui import update_checker
    from sst.version import update_manifest_url

    captured: dict[str, str] = {}

    def fake_fetch_json(url: str, *, timeout_sec: float):
        captured["url"] = url
        assert timeout_sec == 5.0
        return {
            "version": "1.2.6",
            "release_url": "https://example.test/releases/v1.2.6",
            "download_url": "https://example.test/windows.zip",
        }

    monkeypatch.setattr(update_checker, "_fetch_json", fake_fetch_json)

    result = update_checker.check_for_update(
        current_version="1.0.1",
        platform_key="windows-x64",
    )

    assert result.error == ""
    assert result.platform_key == "windows-x64"
    assert result.update_available is True
    assert captured["url"] == update_manifest_url("windows-x64")


def test_update_checker_treats_missing_platform_manifest_as_unavailable(monkeypatch):
    from sst.ui import update_checker

    def fake_fetch_json(url: str, *, timeout_sec: float):
        raise update_checker.UpdateManifestNotFound

    monkeypatch.setattr(update_checker, "_fetch_json", fake_fetch_json)

    result = update_checker.check_for_update(
        current_version="1.0.4",
        platform_key="windows-x64",
    )

    assert result.error == ""
    assert result.platform_key == "windows-x64"
    assert result.update_available is False
    assert result.manifest_missing is True


def test_fetch_json_maps_http_404_to_missing_manifest(monkeypatch):
    from sst.ui import update_checker

    def fake_urlopen(*args, **kwargs):
        raise urllib.error.HTTPError(
            url="https://example.test/updates/windows-x64.json",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(update_checker.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(update_checker.UpdateManifestNotFound):
        update_checker._fetch_json(
            "https://example.test/updates/windows-x64.json",
            timeout_sec=0.1,
        )


def test_versions_page_url_includes_current_version_and_platform():
    from sst.ui.update_checker import versions_page_url

    url = versions_page_url(
        current_version="1.0.2",
        platform_key="macos-arm64",
        base_url="https://example.test/downloads/?utm=release&current=old",
    )

    assert url == (
        "https://example.test/downloads/?utm=release&current=1.0.2&platform=macos-arm64"
    )
