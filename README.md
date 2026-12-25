# raugen-pdf

raugen-pdf is a desktop PDF editor for Windows, macOS, and Linux. Open PDFs and images, arrange pages, add marks, protect files, and export PDF, images, text, or Office documents.

![raugen-pdf with a three-page sample document, page thumbnails, and the Page inspector](docs/ui/studio.png)

## Download

| System | Package | How to open |
| --- | --- | --- |
| Windows | [raugen-pdf.exe](https://images.raugen.com/raugen-open-source/raugen-pdf.exe) | Open the downloaded file |
| Linux | [raugen-pdf-linux](https://images.raugen.com/raugen-open-source/raugen-pdf-linux) | Make the file executable, then open it |
| Apple Silicon Mac | [raugen-pdf-macos-arm64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-arm64.dmg) | Open the disk image and drag **raugen-pdf** to Applications |
| Intel Mac | [raugen-pdf-macos-x86_64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-x86_64.dmg) | Open the disk image and drag **raugen-pdf** to Applications |

Packaged builds include Python and Qt. The editor runs without a separate Python install. The Mac packages require macOS 15 or newer.

On Linux:

```bash
chmod +x raugen-pdf-linux
./raugen-pdf-linux
```

## What you can do

- Open PDFs, images, text, CSV, HTML, Office files, and e-books
- Merge several files into one document
- Reorder, rotate, duplicate, insert, and delete pages
- Watermark pages and add page numbers
- Place a signature, QR code, or barcode
- Set page size, orientation, fit, and margin
- Compare two PDFs in the viewer
- Compress, split, repair, crop, redact, protect, and unlock
- Export PDF, PNG, JPG, WEBP, TIFF, GIF, text, Word, Excel, or PowerPoint
- Search the extracted text of the open document

See the [user guide](docs/DESKTOP.md) for the workspace, menus, and step-by-step tasks.

![Watermark and page-number controls on the Add tab](docs/ui/add.png)

## Supported files

| Kind | Formats |
| --- | --- |
| PDF | `.pdf` |
| Images | `.png` `.jpg` `.jpeg` `.webp` `.gif` `.bmp` `.tif` `.tiff` |
| Text | `.txt` `.csv` `.html` `.htm` |
| Office | `.doc` `.docx` `.rtf` `.odt` `.xls` `.xlsx` `.ods` `.ppt` `.pptx` `.odp` |
| E-books | `.epub` `.mobi` `.azw3` `.djvu` `.pdb` |

Office files convert to PDF with LibreOffice. HTML uses LibreOffice when it is installed. EPUB files are unpacked and converted with LibreOffice. Other e-books convert with Calibre.

## Optional tools

These tools add conversions that the packaged editor does not bundle:

| Tool | Used for |
| --- | --- |
| LibreOffice | Word, Excel, PowerPoint, HTML, EPUB, and PalmDoc import |
| Calibre | MOBI, AZW3, DJVU, and other e-book import |
| OCRmyPDF, Tesseract, and Ghostscript | Searchable PDFs and PDF/A |
| Ghostscript | Compression that keeps selectable text |

When Ghostscript is installed, **Compress PDF** keeps selectable text. Without Ghostscript, compression still writes a PDF by rendering each page as an image.

## Documentation

- [Documentation index](docs/README.md) — all raugen-pdf documents
- [User guide](docs/DESKTOP.md) — workspace, menus, editing, conversion, and shortcuts
- [Screenshots](docs/ui/README.md) — sample views of the editor
- [Packaging](packaging/README.md) — build the Windows, macOS, and Linux packages

## Install from source

Python 3.11 or later is required.

```bash
git clone https://github.com/raugen-ai/raugen-pdf.git
cd raugen-pdf
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m raugen_pdf
```

On Windows, use `.venv\Scripts\python.exe -m raugen_pdf`.

## License

Apache-2.0. See [LICENSE](LICENSE).
