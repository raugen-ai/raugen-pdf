# raugen-pdf

raugen-pdf is a local PDF editor for Windows, macOS, and Linux. Open PDFs, images, text, and CSV files, arrange pages, add marks, protect files, and export PDF, images, text, or Office documents. The studio opens in your browser and keeps files on this device. The same package can also be imported from another Python program.

The online PDF studio is [PDF Editing Studio](https://raugen.com/ai-studio/pdf-editing-studio) on raugen.com.

![raugen-pdf with a three-page sample document, page thumbnails, and the Page inspector](docs/ui/studio.png)

## Download

| System | Package | How to open |
| --- | --- | --- |
| Windows | [raugen-pdf.exe](https://images.raugen.com/raugen-open-source/raugen-pdf.exe) | Open the downloaded file |
| Linux | [raugen-pdf-linux](https://images.raugen.com/raugen-open-source/raugen-pdf-linux) | Make the file executable, then open it |
| Apple Silicon Mac | [raugen-pdf-macos-arm64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-arm64.dmg) | Open the disk image and drag **raugen-pdf** to Applications |
| Intel Mac | [raugen-pdf-macos-x86_64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-x86_64.dmg) | Open the disk image and drag **raugen-pdf** to Applications |

The published packages are the current desktop downloads. They include Python and open without a separate install. The Mac packages require macOS 15 or newer. Files stay on this device. Running from source opens the local studio in your browser.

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

See the [user guide](docs/DESKTOP.md) for the workspace and step-by-step tasks.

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
- A browser, when running the studio from source
- No separate Python install for the published desktop packages

## Start the studio

Install [Python 3.11 or later](https://www.python.org/downloads/), then clone the repository and start the studio. The first start creates a local environment, installs the package, and opens [http://127.0.0.1:8771/](http://127.0.0.1:8771/). Later starts reuse that environment.

Windows: double-click `run.bat`, or:

```powershell
git clone https://github.com/raugen-ai/raugen-pdf.git
cd raugen-pdf
py -3 run.py
```

macOS: double-click `run.command`, or:

```bash
git clone https://github.com/raugen-ai/raugen-pdf.git
cd raugen-pdf
python3 run.py
```

Linux:

```bash
git clone https://github.com/raugen-ai/raugen-pdf.git
cd raugen-pdf
make run
```

Use `--no-browser` on a headless host, or `--port 8871` for another port. `make test` runs the test suite. `make package` builds the desktop package for the current system.

Without cloning the repository:

```bash
pip install git+https://github.com/raugen-ai/raugen-pdf.git
python -m raugen_pdf
```

On Windows, use `py -3 -m pip install git+https://github.com/raugen-ai/raugen-pdf.git` and `py -3 -m raugen_pdf`.

## Use from Python

Install the package in the environment that will import it:

```bash
pip install git+https://github.com/raugen-ai/raugen-pdf.git
```

The import name is `raugen_pdf`. Importing the library does not start the studio.

```python
from raugen_pdf import Engine

pdf = Engine.from_path("report.pdf")
print(pdf.extract_text())
pdf.rotate(90)
pdf.export_pdf("rotated.pdf")
```

The [library guide](docs/LIBRARY.md) lists the engine and every public function, including merge, export, compress, protect, and redact.

## Build a desktop package

The [packaging guide](packaging/README.md) builds `raugen-pdf.exe`, `raugen-pdf-linux`, and the two Mac disk images. Each package includes the editor and Python.

## Documentation

- [Documentation index](docs/README.md) — all raugen-pdf documents
- [User guide](docs/DESKTOP.md) — workspace, editing, conversion, and shortcuts
- [Python library](docs/LIBRARY.md) — install, examples, and the public API
- [Screenshots](docs/ui/README.md) — sample views of the editor
- [Packaging](packaging/README.md) — build the Windows, macOS, and Linux packages

## License

Apache-2.0. See [LICENSE](LICENSE).
