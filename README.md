# RauGen PDF Editing Studio

Desktop PDF studio in Qt and Python, with the same layout as the RauGen web app: menu bar, toolbar, pages panel, viewer, properties, and status bar.

![RauGen PDF Editing Studio with a three-page sample document, page thumbnails, and the Page inspector](docs/ui/studio.png)

The screenshots in this repository are captures of the running Linux application. See the [desktop guide](docs/DESKTOP.md) for watermark, layout, export, and search views.

## Download and install

Packaged builds include Python and Qt. Users do not install those separately.

| System | File | How to build |
| --- | --- | --- |
| Windows x86_64 | `dist/release/RauGen-PDF-Studio-Windows.exe` | `packaging/build_windows_docker.sh` on Linux, or `packaging/build_windows.ps1` on Windows |
| macOS | `dist/release/RauGen-PDF-Studio-macOS.dmg` | `packaging/build_macos.sh` on a Mac |
| Linux x86_64 | `dist/release/RauGen-PDF-Studio-Linux` | `.venv/bin/python packaging/build.py` |

Open the Windows EXE or the Linux binary directly. On a Mac, open the DMG and drag **RauGen PDF Studio** to Applications.

These are unsigned development builds. The Windows EXE starts under Wine with the bundled Qt ICU libraries. A native Windows launch has not been checked on this Linux host. A Mac DMG has to be built on macOS; this tree does not currently contain one. See the [packaging guide](packaging/README.md).

## Run from source

```bash
cd raugen-pdf
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m raugen_pdf
```

## What it does

Open PDFs and images, merge and reorder pages, rotate, delete, duplicate, insert blanks, watermark, number pages, sign, add a QR code or barcode, compare two PDFs, compress, split, and export PDF, images, GIF, text, Word, Excel, or PowerPoint.

Office, HTML, and e-book conversion uses LibreOffice. OCR and PDF/A use OCRmyPDF and Tesseract. Ghostscript keeps text when compressing.

![Watermark and page-number controls on the Add tab](docs/ui/add.png)

## Optional system tools

- LibreOffice: Word, Excel, PowerPoint, HTML, e-books
- OCRmyPDF + Tesseract: searchable PDFs and PDF/A
- Ghostscript: text-preserving compression

## Tests

```bash
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

## Screenshots

Reproduce the captures with:

```bash
.venv/bin/python docs/capture_screenshots.py
```

## License

Apache-2.0
