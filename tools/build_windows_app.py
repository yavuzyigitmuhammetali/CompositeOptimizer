"""Build and zip the Windows x64 desktop application."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

import certifi

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from sst.version import APP_NAME, APP_VERSION  # noqa: E402


APP_DIR_NAME = APP_NAME
APP_EXE_NAME = f"{APP_NAME}.exe"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=APP_VERSION)
    parser.add_argument("--dist-dir", type=Path, default=PROJECT_DIR / "dist")
    parser.add_argument("--build-dir", type=Path, default=PROJECT_DIR / "build")
    parser.add_argument("--no-zip", action="store_true")
    args = parser.parse_args()

    if sys.platform != "win32":
        raise SystemExit("Windows builds must run on Windows.")

    version = normalize_version(args.version)
    dist_dir = args.dist_dir.resolve()
    build_dir = args.build_dir.resolve()
    pyinstaller_build_dir = build_dir / "pyinstaller-windows"
    spec_path = pyinstaller_build_dir / "SST Composite Optimizer.windows.spec"

    pyinstaller_build_dir.mkdir(parents=True, exist_ok=True)
    dist_dir.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(_spec_text(), encoding="utf-8")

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

    app_dir = dist_dir / APP_DIR_NAME
    exe_path = app_dir / APP_EXE_NAME
    if not exe_path.exists():
        raise SystemExit(f"Expected executable was not created: {exe_path}")

    if args.no_zip:
        print(exe_path)
        return 0

    zip_path = dist_dir / f"SST-Composite-Optimizer-v{version}-Windows-x64.zip"
    if zip_path.exists():
        zip_path.unlink()
    zip_directory(app_dir, zip_path)

    print(f"app={app_dir}")
    print(f"exe={exe_path}")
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


def zip_directory(source_dir: Path, zip_path: Path) -> None:
    root_name = source_dir.name
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                archive.write(path, Path(root_name) / path.relative_to(source_dir))


def _spec_text() -> str:
    project = repr(str(PROJECT_DIR))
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
"""


if __name__ == "__main__":
    raise SystemExit(main())
