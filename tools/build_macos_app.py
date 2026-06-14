"""Build and zip the macOS arm64 desktop application."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

import certifi

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from sst.version import APP_BUNDLE_IDENTIFIER, APP_NAME, APP_VERSION  # noqa: E402


APP_BUNDLE_NAME = f"{APP_NAME}.app"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=APP_VERSION)
    parser.add_argument("--dist-dir", type=Path, default=PROJECT_DIR / "dist")
    parser.add_argument("--build-dir", type=Path, default=PROJECT_DIR / "build")
    parser.add_argument("--no-zip", action="store_true")
    args = parser.parse_args()

    version = normalize_version(args.version)
    dist_dir = args.dist_dir.resolve()
    build_dir = args.build_dir.resolve()
    pyinstaller_build_dir = build_dir / "pyinstaller"
    spec_path = pyinstaller_build_dir / "SST Composite Optimizer.generated.spec"

    pyinstaller_build_dir.mkdir(parents=True, exist_ok=True)
    dist_dir.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(_spec_text(version), encoding="utf-8")

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--clean",
            "--noconfirm",
            "--distpath",
            str(dist_dir),
            "--workpath",
            str(pyinstaller_build_dir),
            str(spec_path),
        ],
        cwd=PROJECT_DIR,
        check=True,
    )

    app_path = dist_dir / APP_BUNDLE_NAME
    if not app_path.exists():
        raise SystemExit(f"Expected app bundle was not created: {app_path}")

    if args.no_zip:
        print(app_path)
        return 0

    zip_path = dist_dir / f"SST-Composite-Optimizer-v{version}-macOS-arm64.zip"
    if zip_path.exists():
        zip_path.unlink()
    subprocess.run(
        [
            "ditto",
            "-c",
            "-k",
            "--sequesterRsrc",
            "--keepParent",
            str(app_path),
            str(zip_path),
        ],
        cwd=PROJECT_DIR,
        check=True,
    )
    print(f"app={app_path}")
    print(f"zip={zip_path}")
    print(f"sha256={sha256_file(zip_path)}")
    return 0


def normalize_version(value: str) -> str:
    text = str(value or "").strip()
    if text.startswith("v"):
        text = text[1:]
    if not text:
        raise SystemExit("Version cannot be empty.")
    return text


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _spec_text(version: str) -> str:
    project = repr(str(PROJECT_DIR))
    bundle_identifier = repr(APP_BUNDLE_IDENTIFIER)
    certifi_cacert = repr(certifi.where())
    return f"""# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules


PROJECT_DIR = Path({project})
BINARIES = collect_dynamic_libs("ortools")
HIDDEN_IMPORTS = collect_submodules("sst.ui") + ["sst.worker_main"]
DATA_FILES = [
    (str(PROJECT_DIR / "i18n" / "sst_en_US.qm"), "i18n"),
    (str(PROJECT_DIR / "i18n" / "sst_tr_TR.qm"), "i18n"),
    (str(PROJECT_DIR / "sst" / "ui" / "assets"), "sst/ui/assets"),
    ({certifi_cacert}, "certifi"),
]

a = Analysis(
    [str(PROJECT_DIR / "sst" / "ui_main.py")],
    pathex=[str(PROJECT_DIR)],
    binaries=BINARIES,
    datas=DATA_FILES,
    hiddenimports=HIDDEN_IMPORTS,
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SST Composite Optimizer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="SST Composite Optimizer",
)
app = BUNDLE(
    coll,
    name="SST Composite Optimizer.app",
    icon=None,
    bundle_identifier={bundle_identifier},
    info_plist={{
        "CFBundleShortVersionString": "{version}",
        "CFBundleVersion": "{version}",
        "NSHighResolutionCapable": True,
    }},
)
"""


if __name__ == "__main__":
    raise SystemExit(main())
