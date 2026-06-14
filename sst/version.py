"""Application identity and public update endpoints."""

from __future__ import annotations

APP_NAME = "SST Composite Optimizer"
APP_VERSION = "1.0.4"
APP_BUNDLE_IDENTIFIER = "com.tusas.sst-composite-optimizer"

DOWNLOADS_REPO_OWNER = "yavuzyigitmuhammetali"
DOWNLOADS_REPO_NAME = "CompositeOptimizer-downloads"
DOWNLOADS_PAGES_BASE_URL = (
    f"https://{DOWNLOADS_REPO_OWNER}.github.io/{DOWNLOADS_REPO_NAME}"
)

UPDATE_PLATFORM_MACOS_ARM64 = "macos-arm64"
UPDATE_PLATFORM_WINDOWS_X64 = "windows-x64"
UPDATE_PLATFORM_LINUX_X64 = "linux-x64"
ALL_VERSIONS_URL = DOWNLOADS_PAGES_BASE_URL


def update_manifest_url(platform_key: str = UPDATE_PLATFORM_MACOS_ARM64) -> str:
    platform_id = str(platform_key or UPDATE_PLATFORM_MACOS_ARM64).strip()
    return f"{DOWNLOADS_PAGES_BASE_URL}/updates/{platform_id}.json"


UPDATE_MANIFEST_URL = update_manifest_url(UPDATE_PLATFORM_MACOS_ARM64)
