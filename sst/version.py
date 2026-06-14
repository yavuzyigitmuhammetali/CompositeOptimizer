"""Application identity and public update endpoints."""

from __future__ import annotations

APP_NAME = "SST Composite Optimizer"
APP_VERSION = "1.0.3"
APP_BUNDLE_IDENTIFIER = "com.tusas.sst-composite-optimizer"

DOWNLOADS_REPO_OWNER = "yavuzyigitmuhammetali"
DOWNLOADS_REPO_NAME = "CompositeOptimizer-downloads"
DOWNLOADS_PAGES_BASE_URL = (
    f"https://{DOWNLOADS_REPO_OWNER}.github.io/{DOWNLOADS_REPO_NAME}"
)

UPDATE_PLATFORM_MACOS_ARM64 = "macos-arm64"
UPDATE_MANIFEST_URL = (
    f"{DOWNLOADS_PAGES_BASE_URL}/updates/{UPDATE_PLATFORM_MACOS_ARM64}.json"
)
ALL_VERSIONS_URL = DOWNLOADS_PAGES_BASE_URL
