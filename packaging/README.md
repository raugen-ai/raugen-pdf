# Packaging raugen-pdf

Packaged builds freeze the editor with PyInstaller. The resulting file includes Python and Qt, so users can open it without installing those separately.

| System | Package | Download |
| --- | --- | --- |
| Windows | `raugen-pdf.exe` | [raugen-pdf.exe](https://images.raugen.com/raugen-open-source/raugen-pdf.exe) |
| Linux | `raugen-pdf-linux` | [raugen-pdf-linux](https://images.raugen.com/raugen-open-source/raugen-pdf-linux) |
| macOS | `raugen-pdf.dmg` | Built on macOS |

LibreOffice, OCRmyPDF, Tesseract, and Ghostscript are not bundled. Users install those tools when they need Office import, OCR, PDF/A, or text-preserving compression.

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

On a Mac:

```bash
packaging/build_macos.sh
```

The Mac build writes `dist/release/raugen-pdf.dmg`. Open the disk image and drag **raugen-pdf** to Applications.

## Publish

Upload the finished packages to:

- `https://images.raugen.com/raugen-open-source/raugen-pdf.exe`
- `https://images.raugen.com/raugen-open-source/raugen-pdf-linux`
- `https://images.raugen.com/raugen-open-source/raugen-pdf.dmg`

Then point the product README download table at those URLs.
