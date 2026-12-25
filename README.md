# raugen-pdf

raugen-pdf is a desktop PDF editor. Open PDFs and images, arrange pages, add marks, and export PDF, images, or Office files.

![raugen-pdf with a three-page sample document, page thumbnails, and the Page inspector](docs/ui/studio.png)

## Download

| System | File |
| --- | --- |
| Windows | [raugen-pdf.exe](https://images.raugen.com/raugen-open-source/raugen-pdf.exe) |
| Linux | [raugen-pdf-linux](https://images.raugen.com/raugen-open-source/raugen-pdf-linux) |
| macOS | `raugen-pdf.dmg` |

On Windows, open `raugen-pdf.exe`. On Linux, open `raugen-pdf-linux`. On a Mac, open `raugen-pdf.dmg` and drag **raugen-pdf** to Applications.

Packaged builds include everything needed to run the editor.

## Features

- Open PDFs and images
- Merge, reorder, rotate, duplicate, and delete pages
- Insert blank pages
- Watermark and number pages
- Add a signature, QR code, or barcode
- Compare two PDFs
- Compress and split
- Export PDF, PNG, JPG, GIF, text, Word, Excel, or PowerPoint

See the [user guide](docs/DESKTOP.md) for the menus, panels, and export steps.

![Watermark and page-number controls on the Add tab](docs/ui/add.png)

## Optional tools

Some conversions use tools already installed on the computer:

- LibreOffice for Word, Excel, PowerPoint, HTML, and e-books
- OCRmyPDF and Tesseract for searchable PDFs and PDF/A
- Ghostscript to keep text when compressing

## Install from source

```bash
git clone https://github.com/raugen-ai/raugen-pdf.git
cd raugen-pdf
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m raugen_pdf
```

## License

Apache-2.0
