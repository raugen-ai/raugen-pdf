# Packaging raugen-pdf

Windows and Linux packages freeze the editor with PyInstaller. Mac packages include a private CPython runtime and the editor's Python libraries. Each package includes Python and Qt, so users can open it without installing those separately.

| System | Package | Download |
| --- | --- | --- |
| Windows | `raugen-pdf.exe` | [raugen-pdf.exe](https://images.raugen.com/raugen-open-source/raugen-pdf.exe) |
| Linux | `raugen-pdf-linux` | [raugen-pdf-linux](https://images.raugen.com/raugen-open-source/raugen-pdf-linux) |
| Apple Silicon Mac | `raugen-pdf-macos-arm64.dmg` | [raugen-pdf-macos-arm64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-arm64.dmg) |
| Intel Mac | `raugen-pdf-macos-x86_64.dmg` | [raugen-pdf-macos-x86_64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-x86_64.dmg) |

LibreOffice, Calibre, OCRmyPDF, Tesseract, and Ghostscript are not bundled. Users install those tools when they need Office or e-book import, OCR, PDF/A, or text-preserving compression.

## Requirements

- Python 3.11 or later
- The project pack extra, which installs PyInstaller

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[pack]"
```

## Linux

On Linux:

```bash
.venv/bin/python packaging/build.py
```

The build writes `dist/release/raugen-pdf-linux`.

The frozen builds replace personal home directories in Python's build settings
with `/opt/build`. Windows and Linux builds inspect the decompressed package for
the builder's home directory and checkout path before copying it to `dist/release`.
To repeat that check locally, run

```bash
.venv/bin/python packaging/build_privacy.py dist/release/raugen-pdf-linux
```

## Windows

On Windows:

```powershell
packaging/build_windows.ps1
```

On Linux, with Docker:

```bash
packaging/build_windows_docker.sh
```

The Windows build writes `dist/release/raugen-pdf.exe`. It also downloads the ICU libraries Qt needs on Windows and stores them in `packaging/windows-icu/`.

## macOS

```bash
packaging/build_macos.sh
```

The Mac build writes `dist/release/raugen-pdf-macos-arm64.dmg` and `dist/release/raugen-pdf-macos-x86_64.dmg`. Each disk image contains `raugen-pdf.app` and an Applications shortcut. Open the image and drag **raugen-pdf** to Applications. These packages require macOS 15 or newer.

## Publish

Upload the finished packages to:

- `https://images.raugen.com/raugen-open-source/raugen-pdf.exe`
- `https://images.raugen.com/raugen-open-source/raugen-pdf-linux`
- `https://images.raugen.com/raugen-open-source/raugen-pdf-macos-arm64.dmg`
- `https://images.raugen.com/raugen-open-source/raugen-pdf-macos-x86_64.dmg`

Then point the product README download table at those URLs.
