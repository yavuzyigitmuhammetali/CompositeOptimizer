"""Public release manifest checking for desktop updates."""

from __future__ import annotations

import json
import platform
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping

import certifi

from sst.version import (
    ALL_VERSIONS_URL,
    UPDATE_PLATFORM_LINUX_X64,
    UPDATE_PLATFORM_MACOS_ARM64,
    UPDATE_PLATFORM_WINDOWS_X64,
    update_manifest_url,
)


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    release_url: str
    download_url: str
    sha256: str
    notes: str
    all_versions_url: str


@dataclass(frozen=True)
class UpdateCheckResult:
    current_version: str
    platform_key: str
    update_available: bool
    info: UpdateInfo | None = None
    error: str = ""
    manifest_missing: bool = False


class UpdateManifestNotFound(RuntimeError):
    """Raised when the public manifest has not been published for a platform."""


def current_update_platform() -> str:
    machine = platform.machine().lower()
    if sys.platform == "darwin" and machine in {"arm64", "aarch64"}:
        return UPDATE_PLATFORM_MACOS_ARM64
    if sys.platform == "darwin":
        return "macos-x64"
    if sys.platform.startswith("win"):
        return UPDATE_PLATFORM_WINDOWS_X64
    if sys.platform.startswith("linux"):
        return UPDATE_PLATFORM_LINUX_X64
    return "unsupported"


def is_newer_version(candidate: str, current: str) -> bool:
    candidate_key = _version_key(candidate)
    current_key = _version_key(current)
    if candidate_key is None or current_key is None:
        return str(candidate).strip() != str(current).strip()
    return candidate_key > current_key


def check_for_update(
    *,
    current_version: str,
    manifest_url: str | None = None,
    platform_key: str | None = None,
    timeout_sec: float = 5.0,
) -> UpdateCheckResult:
    platform_id = platform_key or current_update_platform()
    url = manifest_url or update_manifest_url(platform_id)
    try:
        payload = _fetch_json(url, timeout_sec=timeout_sec)
        info = _parse_update_info(payload)
    except UpdateManifestNotFound:
        return UpdateCheckResult(
            current_version=current_version,
            platform_key=platform_id,
            update_available=False,
            manifest_missing=True,
        )
    except Exception as exc:
        return UpdateCheckResult(
            current_version=current_version,
            platform_key=platform_id,
            update_available=False,
            error=str(exc),
        )

    return UpdateCheckResult(
        current_version=current_version,
        platform_key=platform_id,
        update_available=is_newer_version(info.version, current_version),
        info=info,
    )


def versions_page_url(
    *,
    current_version: str,
    platform_key: str | None = None,
    base_url: str = ALL_VERSIONS_URL,
) -> str:
    platform_id = platform_key or current_update_platform()
    parts = urllib.parse.urlsplit(str(base_url or ALL_VERSIONS_URL))
    query_items = [
        (key, value)
        for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if key not in {"current", "platform"}
    ]
    query_items.extend(
        [
            ("current", str(current_version or "").strip()),
            ("platform", platform_id),
        ]
    )
    path = parts.path
    if path and not path.endswith("/") and "." not in path.rsplit("/", 1)[-1]:
        path = f"{path}/"
    return urllib.parse.urlunsplit(
        parts._replace(path=path, query=urllib.parse.urlencode(query_items))
    )


def _fetch_json(url: str, *, timeout_sec: float) -> Mapping[str, Any]:
    request = urllib.request.Request(
        str(url),
        headers={
            "Accept": "application/json",
            "User-Agent": "SST-Composite-Optimizer-Updater",
        },
    )
    try:
        context = ssl.create_default_context(cafile=certifi.where())
        with urllib.request.urlopen(
            request, timeout=timeout_sec, context=context
        ) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateManifestNotFound(
                "No update manifest has been published for this platform yet."
            ) from exc
        raise RuntimeError(f"Unable to check for updates: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Unable to check for updates: {exc.reason}") from exc

    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise RuntimeError("Update manifest is not valid JSON.") from exc

    if not isinstance(payload, dict):
        raise RuntimeError("Update manifest must be a JSON object.")
    return payload


def _parse_update_info(payload: Mapping[str, Any]) -> UpdateInfo:
    version = str(payload.get("version") or "").strip()
    release_url = str(payload.get("release_url") or "").strip()
    download_url = str(payload.get("download_url") or "").strip()
    sha256 = str(payload.get("sha256") or "").strip()
    notes = str(payload.get("notes") or "").strip()
    all_versions_url = str(payload.get("all_versions_url") or "").strip()

    if not version:
        raise RuntimeError("Update manifest is missing version.")
    if not release_url and not download_url:
        raise RuntimeError("Update manifest is missing download links.")

    return UpdateInfo(
        version=version,
        release_url=release_url,
        download_url=download_url,
        sha256=sha256,
        notes=notes,
        all_versions_url=all_versions_url or ALL_VERSIONS_URL,
    )


def _version_key(value: str) -> tuple[int, int, int] | None:
    text = str(value or "").strip()
    match = re.match(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", text)
    if match is None:
        return None
    return tuple(int(part or "0") for part in match.groups())
