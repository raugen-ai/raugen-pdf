# Packaging the desktop studio

The packaged apps freeze the Qt studio with PyInstaller. Users run one binary or disk image; they do not install Python or Qt.

| Target | Output | Build host |
| --- | --- | --- |
| Linux x86_64 | `dist/release/RauGen-PDF-Studio-Linux` | Linux |
| Windows x86_64 | `dist/release/RauGen-PDF-Studio-Windows.exe` | Windows, or Linux with Docker and Wine |
| macOS | `dist/release/RauGen-PDF-Studio-macOS.dmg` | macOS |

Optional LibreOffice, OCRmyPDF, Tesseract, and Ghostscript are not bundled.

## Linux

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[pack]"
.venv/bin/python packaging/build.py
```

## Windows EXE

On Windows:

```powershell
packaging/build_windows.ps1
```

On Linux, with Docker:

```bash
packaging/build_windows_docker.sh
```

The Windows build downloads ICU 78 DLLs into `packaging/windows-icu/` and places them beside `Qt6Core.dll`. Qt loads `icuuc.dll` from that folder. The download is cached locally and is not committed.

## macOS DMG

On a Mac:

```bash
packaging/build_macos.sh
```

The script builds `RauGen PDF Studio.app` and wraps it in a DMG with an Applications link. This Linux workspace cannot run `hdiutil`, so it cannot produce that DMG.

## GitHub release workflow

`.github/workflows/release.yml` builds the Mac DMG and Windows EXE on `macos-latest` and `windows-latest`. A `v*` tag publishes those files to a GitHub release. The workflow needs a GitHub remote.
