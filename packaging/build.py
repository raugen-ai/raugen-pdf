"""Build a frozen raugen-pdf app for the current operating system."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"
DIST = ROOT / "dist"
RELEASE = DIST / "release"
APP_NAME = "raugen-pdf"


def run(command: list[str]) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.check_call(command, cwd=ROOT)


def ensure_icons() -> None:
    studio_ico = PACKAGING / "icons" / "studio.ico"
    studio_png = PACKAGING / "icons" / "studio.png"
    if not studio_ico.exists() or not studio_png.exists():
        run([sys.executable, str(PACKAGING / "make_icons.py")])
    iconset = PACKAGING / "icons" / "studio.iconset"
    icns = PACKAGING / "icons" / "studio.icns"
    if platform.system() == "Darwin" and iconset.exists():
        run(["iconutil", "-c", "icns", str(iconset), "-o", str(icns)])


def ensure_windows_icu() -> None:
    if platform.system() == "Windows":
        run([sys.executable, str(PACKAGING / "fetch_windows_icu.py")])


def pyinstaller() -> None:
    run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            str(PACKAGING / "raugen_pdf_studio.spec"),
        ]
    )


def copy_release(source: Path, name: str) -> Path:
    RELEASE.mkdir(parents=True, exist_ok=True)
    target = RELEASE / name
    if target.exists():
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    if source.is_dir():
        shutil.copytree(source, target)
    else:
        shutil.copy2(source, target)
    return target


def build_macos() -> Path:
    app = DIST / f"{APP_NAME}.app"
    if not app.exists():
        raise SystemExit(f"Missing app bundle: {app}")
    dmg = RELEASE / "raugen-pdf.dmg"
    RELEASE.mkdir(parents=True, exist_ok=True)
    if dmg.exists():
        dmg.unlink()
    staging = DIST / "dmg"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir()
    shutil.copytree(app, staging / app.name)
    os.symlink("/Applications", staging / "Applications")
    run(
        [
            "hdiutil",
            "create",
            "-volname",
            APP_NAME,
            "-srcfolder",
            str(staging),
            "-ov",
            "-format",
            "UDZO",
            str(dmg),
        ]
    )
    return dmg


def build_windows() -> Path:
    exe = DIST / f"{APP_NAME}.exe"
    if not exe.exists():
        raise SystemExit(f"Missing Windows executable: {exe}")
    from build_privacy import check_archive

    check_archive(exe)
    return copy_release(exe, "raugen-pdf.exe")


def build_linux() -> Path:
    binary = DIST / APP_NAME
    if not binary.exists():
        raise SystemExit(f"Missing Linux binary: {binary}")
    from build_privacy import check_archive

    check_archive(binary)
    return copy_release(binary, "raugen-pdf-linux")


def main() -> int:
    system = platform.system()
    if system == "Darwin":
        from build_macos_package import main as build_macos_package

        return build_macos_package()
    ensure_icons()
    ensure_windows_icu()
    pyinstaller()
    if system == "Windows":
        artifact = build_windows()
    else:
        artifact = build_linux()
    print(f"Built {artifact}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
