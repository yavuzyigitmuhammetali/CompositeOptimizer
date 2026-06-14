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
    UPDATE_PLATFORM_LINUX_X64,
    UPDATE_PLATFORM_MACOS_ARM64,
    UPDATE_PLATFORM_WINDOWS_X64,
)


PLATFORMS = [
    (UPDATE_PLATFORM_MACOS_ARM64, "macOS arm64"),
    (UPDATE_PLATFORM_WINDOWS_X64, "Windows x64"),
    (UPDATE_PLATFORM_LINUX_X64, "Linux x64"),
]
PLATFORM_KEYS = {key for key, _label in PLATFORMS}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--download-url", required=True)
    parser.add_argument("--release-url", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument(
        "--platform",
        choices=sorted(PLATFORM_KEYS),
        default=UPDATE_PLATFORM_MACOS_ARM64,
    )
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
        platform_key=args.platform,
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
    latest_downloads = (
        latest.get("downloads") if isinstance(latest.get("downloads"), dict) else {}
    )
    latest_platform_download = latest_downloads.get(args.platform, {})
    latest_manifest = {
        "version": latest["version"],
        "release_url": latest.get("release_url", ""),
        "download_url": latest_platform_download.get("url", ""),
        "sha256": latest_platform_download.get("sha256", ""),
        "notes": latest.get("notes", ""),
        "all_versions_url": args.pages_base_url.rstrip("/") + "/",
    }

    updates_dir = out_dir / "updates"
    updates_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "versions.json", versions_payload)
    _write_json(updates_dir / f"{args.platform}.json", latest_manifest)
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
    platform_key: str,
    notes: str,
    release_url: str,
    download_url: str,
    sha256: str,
) -> dict[str, Any]:
    versions = [item for item in payload.get("versions", []) if isinstance(item, dict)]
    existing = next(
        (
            item
            for item in versions
            if normalize_version(str(item.get("version", ""))) == version
        ),
        {},
    )
    retained = [
        item
        for item in versions
        if normalize_version(str(item.get("version", ""))) != version
    ]
    downloads = (
        dict(existing.get("downloads", {}))
        if isinstance(existing.get("downloads"), dict)
        else {}
    )
    downloads[platform_key] = {
        "url": download_url,
        "sha256": sha256,
    }
    retained.append(
        {
            "version": version,
            "tag": tag,
            "notes": notes,
            "release_url": release_url,
            "downloads": downloads,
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
      --newer-release-from: #fff7d6;
      --newer-release-to: #ffed9d;
    }}
    body {{ margin: 0; }}
    main {{ max-width: 1120px; margin: 0 auto; padding: 40px 20px 56px; }}
    h1 {{ font-size: 28px; margin: 0 0 8px; }}
    p {{ color: #4a5563; line-height: 1.5; }}
    .version-context {{
      display: none;
      margin: 18px 0 0;
      padding: 12px 14px;
      border: 1px solid #b9d8ff;
      background: #edf6ff;
      color: #12395d;
      font-weight: 650;
    }}
    .downloads-table {{
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
      margin-top: 24px;
      background: white;
      border: 1px solid #d8dee8;
    }}
    .downloads-table th:nth-child(1),
    .downloads-table td:nth-child(1) {{ width: 13%; }}
    .downloads-table th:nth-child(2),
    .downloads-table td:nth-child(2),
    .downloads-table th:nth-child(3),
    .downloads-table td:nth-child(3),
    .downloads-table th:nth-child(4),
    .downloads-table td:nth-child(4) {{ width: 14%; }}
    .downloads-table th:nth-child(5),
    .downloads-table td:nth-child(5) {{ width: 45%; }}
    th, td {{
      padding: 12px 14px;
      border-bottom: 1px solid #e6eaf0;
      text-align: left;
      vertical-align: top;
      overflow-wrap: anywhere;
    }}
    th {{ background: #edf1f7; font-weight: 650; }}
    tr:last-child td {{ border-bottom: 0; }}
    tr.newer-than-current {{
      position: relative;
    }}
    tr.newer-than-current td {{
      animation: release-pulse 1.3s ease-in-out infinite alternate;
    }}
    @keyframes release-pulse {{
      from {{
        background: var(--newer-release-from);
        box-shadow: inset 4px 0 0 #f5b301;
      }}
      to {{
        background: var(--newer-release-to);
        box-shadow: inset 4px 0 0 #ffdf68;
      }}
    }}
    a {{ color: #0b5cab; font-weight: 650; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .download-link {{
      display: inline-flex;
      align-items: center;
      min-height: 30px;
    }}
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
      padding: 2px 7px;
      border-radius: 999px;
      background: #d9ebff;
      color: #074d91;
      font-size: 12px;
      font-weight: 700;
    }}
    .version-value {{
      display: inline-flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 6px;
    }}
    .soon {{ color: #7a8491; }}
    .note-details {{ margin-top: 6px; }}
    .note-details summary {{
      cursor: pointer;
      color: #0b5cab;
      font-weight: 650;
    }}
    .note-details div {{
      margin-top: 6px;
      color: #4a5563;
      white-space: pre-wrap;
    }}
    code {{ font-size: 12px; word-break: break-all; }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        background: #11161d;
        color: #eef2f6;
        --newer-release-from: #332b12;
        --newer-release-to: #4a3b0f;
      }}
      p {{ color: #aab4c2; }}
      .version-context {{
        border-color: #245c8f;
        background: #122b41;
        color: #c6e4ff;
      }}
      .downloads-table {{ background: #171d26; border-color: #2c3644; }}
      th {{ background: #202938; }}
      th, td {{ border-bottom-color: #2c3644; }}
      a {{ color: #8fc7ff; }}
      .notice {{ background: #171d26; border-color: #2c3644; }}
      .notice ol {{ color: #aab4c2; }}
      .badge {{ background: #153655; color: #9cd0ff; }}
      .note-details summary {{ color: #8fc7ff; }}
      .note-details div {{ color: #aab4c2; }}
    }}
    @media (max-width: 760px) {{
      main {{ padding: 28px 16px 44px; }}
      h1 {{ font-size: 26px; line-height: 1.18; }}
      .version-context {{ margin-top: 16px; }}
      .downloads-table {{
        display: block;
        border: 0;
        background: transparent;
        margin-top: 20px;
      }}
      .downloads-table thead {{
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }}
      .downloads-table tbody {{
        display: grid;
        gap: 12px;
      }}
      .downloads-table tr {{
        display: grid;
        border: 1px solid #d8dee8;
        background: #ffffff;
      }}
      .downloads-table td {{
        display: grid;
        grid-template-columns: minmax(94px, 32%) minmax(0, 1fr);
        gap: 12px;
        width: auto !important;
        padding: 10px 12px;
        border-bottom: 1px solid #e6eaf0;
      }}
      .downloads-table td:last-child {{ border-bottom: 0; }}
      .downloads-table td::before {{
        content: attr(data-label);
        color: #657181;
        font-size: 12px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0;
      }}
      .downloads-table td[data-label="Notes"] {{
        grid-template-columns: 1fr;
      }}
      .downloads-table td[data-label="Notes"]::before {{
        margin-bottom: -4px;
      }}
      .download-link {{ min-height: 0; }}
      .notice {{ padding: 16px; }}
      @media (prefers-color-scheme: dark) {{
        .downloads-table tr {{
          background: #171d26;
          border-color: #2c3644;
        }}
        .downloads-table td {{
          border-bottom-color: #2c3644;
        }}
        .downloads-table td::before {{ color: #8f9bae; }}
      }}
    }}
    @media (max-width: 420px) {{
      main {{ padding-left: 14px; padding-right: 14px; }}
      .downloads-table td {{
        grid-template-columns: minmax(82px, 30%) minmax(0, 1fr);
        gap: 10px;
        padding: 10px;
      }}
    }}
  </style>
</head>
<body>
  <main>
    <h1>SST Composite Optimizer Downloads</h1>
    <p>Latest version: <strong>{escape(latest or "No release yet")}</strong></p>
    <p>This page hosts public application downloads only. Source code is not published here.</p>
    <div id="version-context" class="version-context" role="status"></div>
    <table class="downloads-table">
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
    <p><small>Update manifests: <code>{escape(pages_base_url.rstrip("/") + "/updates/macos-arm64.json")}</code> · <code>{escape(pages_base_url.rstrip("/") + "/updates/windows-x64.json")}</code> · <code>{escape(pages_base_url.rstrip("/") + "/updates/linux-x64.json")}</code></small></p>
  </main>
  <script>
    const platformLabels = {{
      "macos-arm64": "macOS arm64",
      "windows-x64": "Windows x64",
      "linux-x64": "Linux x64",
    }};
    const parseVersion = (value) => {{
      const match = String(value || "").trim().match(/^v?(\\d+)(?:\\.(\\d+))?(?:\\.(\\d+))?/);
      return match ? match.slice(1).map((part) => Number(part || 0)) : null;
    }};
    const compareVersions = (left, right) => {{
      const a = parseVersion(left);
      const b = parseVersion(right);
      if (!a || !b) return String(left || "").localeCompare(String(right || ""));
      for (let index = 0; index < 3; index += 1) {{
        if (a[index] !== b[index]) return a[index] - b[index];
      }}
      return 0;
    }};
    const params = new URLSearchParams(window.location.search);
    const current = params.get("current");
    const platform = params.get("platform") || "macos-arm64";
    const platformLabel = platformLabels[platform] || platform;
    if (current) {{
      let newerCount = 0;
      document.querySelectorAll("tr[data-version]").forEach((row) => {{
        if (compareVersions(row.dataset.version, current) > 0) {{
          row.classList.add("newer-than-current");
          newerCount += 1;
        }}
      }});
      const context = document.getElementById("version-context");
      if (context) {{
        context.style.display = "block";
        context.textContent = newerCount > 0
          ? `Newer ${{platformLabel}} version${{newerCount === 1 ? "" : "s"}} available for your current version ${{current}}.`
          : `You are viewing downloads for your current version ${{current}}. No newer ${{platformLabel}} version is listed.`;
      }}
    }}
  </script>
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
            cells.append(
                f'<a class="download-link" href="{escape(str(entry["url"]))}">'
                "Download"
                "</a>"
            )
        else:
            cells.append('<span class="soon">Coming soon</span>')
    latest_badge = ' <span class="badge">Latest</span>' if version == latest else ""
    notes = _render_notes(str(item.get("notes") or ""))
    return (
        f'        <tr data-version="{escape(version)}">\n'
        f'          <td data-label="Version"><span class="version-value">'
        f"{escape(version)}{latest_badge}</span></td>\n"
        f'          <td data-label="macOS arm64">{cells[0]}</td>\n'
        f'          <td data-label="Windows x64">{cells[1]}</td>\n'
        f'          <td data-label="Linux x64">{cells[2]}</td>\n'
        f'          <td data-label="Notes">{notes}</td>\n'
        "        </tr>"
    )


def _render_notes(raw_notes: str) -> str:
    notes = str(raw_notes or "").strip()
    if not notes:
        return ""

    summary, details = _split_notes(notes)
    if not details:
        return escape(summary)
    return (
        f"{escape(summary)}"
        '<details class="note-details">'
        "<summary>Read details</summary>"
        f"<div>{escape(details)}</div>"
        "</details>"
    )


def _split_notes(notes: str) -> tuple[str, str]:
    compact = " ".join(notes.split())
    lines = [line.strip() for line in notes.splitlines() if line.strip()]
    if len(compact) <= 140 and len(lines) <= 1:
        return compact, ""

    first_line = lines[0] if lines else compact
    if len(first_line) <= 140:
        summary = first_line
    else:
        boundary = first_line.rfind(" ", 0, 137)
        summary = first_line[: boundary if boundary > 40 else 137].rstrip() + "..."
    return summary, notes


def _version_key(value: str) -> tuple[int, int, int]:
    match = re.match(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(value).strip())
    if match is None:
        return (0, 0, 0)
    return tuple(int(part or "0") for part in match.groups())


if __name__ == "__main__":
    raise SystemExit(main())
