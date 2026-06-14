"""Render the public downloads site and update manifests."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html import escape
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from sst.version import (  # noqa: E402
    DOWNLOADS_PAGES_BASE_URL,
    UPDATE_PLATFORM_MACOS_ARM64,
)


PLATFORMS = [
    ("macos-arm64", "macOS arm64"),
    ("windows-x64", "Windows x64"),
    ("linux-x64", "Linux x64"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--download-url", required=True)
    parser.add_argument("--release-url", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--notes", default="Latest stable release")
    parser.add_argument("--pages-base-url", default=DOWNLOADS_PAGES_BASE_URL)
    args = parser.parse_args()

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    version = normalize_version(args.version)
    tag = f"v{version}"
    versions_payload = _load_versions(out_dir / "versions.json")
    versions_payload = _upsert_version(
        versions_payload,
        version=version,
        tag=tag,
        notes=args.notes,
        release_url=args.release_url,
        download_url=args.download_url,
        sha256=args.sha256,
    )
    versions_payload["versions"] = sorted(
        versions_payload["versions"],
        key=lambda item: _version_key(str(item.get("version", ""))),
        reverse=True,
    )
    versions_payload["latest"] = str(versions_payload["versions"][0]["version"])

    latest = versions_payload["versions"][0]
    macos = latest.get("downloads", {}).get(UPDATE_PLATFORM_MACOS_ARM64, {})
    latest_manifest = {
        "version": latest["version"],
        "release_url": latest.get("release_url", ""),
        "download_url": macos.get("url", ""),
        "sha256": macos.get("sha256", ""),
        "notes": latest.get("notes", ""),
        "all_versions_url": args.pages_base_url.rstrip("/") + "/",
    }

    updates_dir = out_dir / "updates"
    updates_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "versions.json", versions_payload)
    _write_json(updates_dir / f"{UPDATE_PLATFORM_MACOS_ARM64}.json", latest_manifest)
    (out_dir / "index.html").write_text(
        _render_index(versions_payload, pages_base_url=args.pages_base_url),
        encoding="utf-8",
    )
    (out_dir / "README.md").write_text(
        "# SST Composite Optimizer Downloads\n\n"
        "This repository hosts public desktop application downloads only. "
        "The application source code is private.\n",
        encoding="utf-8",
    )
    return 0


def normalize_version(value: str) -> str:
    text = str(value or "").strip()
    return text[1:] if text.startswith("v") else text


def _load_versions(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"latest": "", "versions": []}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"latest": "", "versions": []}
    if not isinstance(payload, dict):
        return {"latest": "", "versions": []}
    versions = payload.get("versions")
    if not isinstance(versions, list):
        payload["versions"] = []
    return payload


def _upsert_version(
    payload: dict[str, Any],
    *,
    version: str,
    tag: str,
    notes: str,
    release_url: str,
    download_url: str,
    sha256: str,
) -> dict[str, Any]:
    versions = [item for item in payload.get("versions", []) if isinstance(item, dict)]
    retained = [
        item
        for item in versions
        if normalize_version(str(item.get("version", ""))) != version
    ]
    retained.append(
        {
            "version": version,
            "tag": tag,
            "notes": notes,
            "release_url": release_url,
            "downloads": {
                UPDATE_PLATFORM_MACOS_ARM64: {
                    "url": download_url,
                    "sha256": sha256,
                }
            },
        }
    )
    payload["versions"] = retained
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _render_index(payload: dict[str, Any], *, pages_base_url: str) -> str:
    latest = str(payload.get("latest") or "")
    rows = "\n".join(
        _render_version_row(item, latest=latest) for item in payload["versions"]
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>SST Composite Optimizer Downloads</title>
  <style>
    :root {{
      color-scheme: light dark;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #f6f7f9;
      color: #17202a;
    }}
    body {{ margin: 0; }}
    main {{ max-width: 1040px; margin: 0 auto; padding: 40px 20px 56px; }}
    h1 {{ font-size: 28px; margin: 0 0 8px; }}
    p {{ color: #4a5563; line-height: 1.5; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin-top: 24px;
      background: white;
      border: 1px solid #d8dee8;
    }}
    th, td {{
      padding: 12px 14px;
      border-bottom: 1px solid #e6eaf0;
      text-align: left;
      vertical-align: top;
    }}
    th {{ background: #edf1f7; font-weight: 650; }}
    tr:last-child td {{ border-bottom: 0; }}
    a {{ color: #0b5cab; font-weight: 650; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .notice {{
      margin-top: 28px;
      padding: 18px 20px;
      border: 1px solid #d8dee8;
      background: #ffffff;
    }}
    .notice h2 {{ margin: 0 0 8px; font-size: 20px; }}
    .notice ol {{ margin: 12px 0 0; padding-left: 22px; color: #4a5563; }}
    .notice li {{ margin: 6px 0; }}
    .badge {{
      display: inline-block;
      margin-left: 8px;
      padding: 2px 7px;
      border-radius: 999px;
      background: #d9ebff;
      color: #074d91;
      font-size: 12px;
      font-weight: 700;
    }}
    .soon {{ color: #7a8491; }}
    code {{ font-size: 12px; word-break: break-all; }}
    @media (prefers-color-scheme: dark) {{
      :root {{ background: #11161d; color: #eef2f6; }}
      p {{ color: #aab4c2; }}
      table {{ background: #171d26; border-color: #2c3644; }}
      th {{ background: #202938; }}
      th, td {{ border-bottom-color: #2c3644; }}
      a {{ color: #8fc7ff; }}
      .notice {{ background: #171d26; border-color: #2c3644; }}
      .notice ol {{ color: #aab4c2; }}
      .badge {{ background: #153655; color: #9cd0ff; }}
    }}
  </style>
</head>
<body>
  <main>
    <h1>SST Composite Optimizer Downloads</h1>
    <p>Latest version: <strong>{escape(latest or "No release yet")}</strong></p>
    <p>This page hosts public application downloads only. Source code is not published here.</p>
    <table>
      <thead>
        <tr>
          <th>Version</th>
          <th>macOS arm64</th>
          <th>Windows x64</th>
          <th>Linux x64</th>
          <th>Notes</th>
        </tr>
      </thead>
      <tbody>
{rows}
      </tbody>
    </table>
    <section class="notice">
      <h2>macOS first launch</h2>
      <p>This app is not Apple-notarized yet, so macOS may show a security warning the first time it is opened.</p>
      <ol>
        <li>Move <strong>SST Composite Optimizer.app</strong> to the Applications folder.</li>
        <li>Try opening the app once. If macOS blocks it, choose <strong>Done</strong>.</li>
        <li>Open <strong>System Settings &gt; Privacy &amp; Security</strong>.</li>
        <li>Find the blocked app message and choose <strong>Open Anyway / Yine de Aç</strong>.</li>
        <li>Open the app again and confirm <strong>Open / Aç</strong>.</li>
      </ol>
    </section>
    <p><small>Update manifest: <code>{escape(pages_base_url.rstrip("/") + "/updates/macos-arm64.json")}</code></small></p>
  </main>
</body>
</html>
"""


def _render_version_row(item: dict[str, Any], *, latest: str) -> str:
    version = str(item.get("version") or "")
    downloads = item.get("downloads") if isinstance(item.get("downloads"), dict) else {}
    cells = []
    for key, _label in PLATFORMS:
        entry = downloads.get(key) if isinstance(downloads, dict) else None
        if isinstance(entry, dict) and entry.get("url"):
            cells.append(f'<a href="{escape(str(entry["url"]))}">Download</a>')
        else:
            cells.append('<span class="soon">Coming soon</span>')
    latest_badge = ' <span class="badge">Latest</span>' if version == latest else ""
    notes = escape(str(item.get("notes") or ""))
    return (
        "        <tr>\n"
        f"          <td>{escape(version)}{latest_badge}</td>\n"
        f"          <td>{cells[0]}</td>\n"
        f"          <td>{cells[1]}</td>\n"
        f"          <td>{cells[2]}</td>\n"
        f"          <td>{notes}</td>\n"
        "        </tr>"
    )


def _version_key(value: str) -> tuple[int, int, int]:
    match = re.match(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(value).strip())
    if match is None:
        return (0, 0, 0)
    return tuple(int(part or "0") for part in match.groups())


if __name__ == "__main__":
    raise SystemExit(main())
