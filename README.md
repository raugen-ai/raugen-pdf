# raugen-pdf

raugen-pdf is a desktop PDF editor for Windows, macOS, and Linux. Open PDFs, images, text, and CSV files, arrange pages, add marks, protect files, and export PDF, images, text, or Office documents. The same package can also be imported from another Python program.

The online PDF studio is [PDF Editing Studio](https://raugen.com/ai-studio/pdf-editing-studio) on raugen.com.

![raugen-pdf with a three-page sample document, page thumbnails, and the Page inspector](docs/ui/studio.png)

## Download

| System | Package | How to open |
| --- | --- | --- |
| Windows | [raugen-pdf.exe](https://images.raugen.com/raugen-open-source/raugen-pdf.exe) | Open the downloaded file |
| Linux | [raugen-pdf-linux](https://images.raugen.com/raugen-open-source/raugen-pdf-linux) | Make the file executable, then open it |
| Apple Silicon Mac | [raugen-pdf-macos-arm64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-arm64.dmg) | Open the disk image and drag **raugen-pdf** to Applications |
| Intel Mac | [raugen-pdf-macos-x86_64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-x86_64.dmg) | Open the disk image and drag **raugen-pdf** to Applications |

Packaged builds include Python and Qt. The editor runs without a separate Python install. The Mac packages require macOS 15 or newer. Files stay on this device.

On Linux:

```bash
chmod +x raugen-pdf-linux
./raugen-pdf-linux
```

## Features

- Open PDFs, images, text, and CSV files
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
| Open | `.pdf` `.png` `.jpg` `.jpeg` `.webp` `.gif` `.bmp` `.tif` `.tiff` `.txt` `.csv` |
| Export | `.pdf` `.png` `.jpg` `.webp` `.tiff` `.gif` `.txt` `.docx` `.xlsx` `.pptx` |

Text and CSV files convert to PDF in the editor. **Compress PDF** writes a smaller PDF by rendering each page as an image.

## Requirements

- Windows, macOS, or Linux
- Python 3.11 or later, when running from source or using the library
- No separate Python install for the packaged desktop builds

## Install from source

Linux and macOS:

```bash
git clone https://github.com/raugen-ai/raugen-pdf.git
cd raugen-pdf
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m raugen_pdf
```

Windows:

```powershell
git clone https://github.com/raugen-ai/raugen-pdf.git
cd raugen-pdf
py -3 -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\python.exe -m raugen_pdf
```

On Linux and macOS, the Makefile runs the same steps from the repository root:

```bash
make install
make run
```

`make test` runs the test suite. `make package` builds the desktop package for the current system.

## Use from Python

Install the package in the environment that will import it:

```bash
pip install git+https://github.com/raugen-ai/raugen-pdf.git
```

The import name is `raugen_pdf`. Importing the library does not open the desktop window.

```python
from raugen_pdf import extract_text, export_pdf, open_document

doc = open_document("report.pdf")
print(extract_text(doc))
doc.rotate(90)
export_pdf(doc, "rotated.pdf")
```

The [library guide](docs/LIBRARY.md) lists every public function, including merge, export, compress, protect, and redact.

## Build a desktop package

The [packaging guide](packaging/README.md) builds `raugen-pdf.exe`, `raugen-pdf-linux`, and the two Mac disk images. Each package includes the editor, Python, and Qt.

## Documentation

- [Documentation index](docs/README.md) — all raugen-pdf documents
- [User guide](docs/DESKTOP.md) — workspace, menus, editing, conversion, and shortcuts
- [Python library](docs/LIBRARY.md) — install, examples, and the public API
- [Screenshots](docs/ui/README.md) — sample views of the editor
- [Packaging](packaging/README.md) — build the Windows, macOS, and Linux packages

## License

Apache-2.0. See [LICENSE](LICENSE).
