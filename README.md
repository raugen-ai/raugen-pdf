# Raugen PDF

Assemble a report from PDFs, scans and spreadsheets saved as CSV. Review page order in the thumbnail strip, add a watermark or page numbers, then download the full document or just the pages a reviewer needs.

[Studio guide](docs/DESKTOP.md) · [Python API](docs/LIBRARY.md) · [Screenshots](docs/ui/README.md) · [Build a desktop package](packaging/README.md)

![The first page of the brief fitted between page thumbnails and page properties](docs/ui/studio.png)

## Send only the cover and closing page

1. Choose **Open** and load a document with at least three pages.
2. In **Pages**, click the first thumbnail. Hold **Ctrl** on Windows or Linux, or **⌘** on macOS, and click the last thumbnail.
3. Check the bottom status bar for **2 selected**. If needed, use **Organize → Rotate right** to turn both pages.
4. Choose **Convert & export → Selected PDF** in the right panel. Open the download and confirm it contains two pages. The full document stays open.

## Run locally

Use [Python 3.11 or later](https://www.python.org/downloads/), Git and a current browser on Windows, macOS or Linux. The included [three-page brief](https://github.com/raugen-ai/raugen-pdf/blob/main/docs/ui/studio-sample.pdf) is a small practice file.

```bash
git clone https://github.com/raugen-ai/raugen-pdf.git
cd raugen-pdf
python3 run.py
```

On Windows, use `py -3 run.py` for the last command or double-click `run.bat`. On macOS you can also open `run.command`.

The launcher creates `.venv` and installs missing dependencies on first use. Allow network access for setup. It opens [127.0.0.1:8771](http://127.0.0.1:8771/) and serves the bundled interface from your computer. Keep the terminal open while you work. Export your files before stopping the server with **Ctrl+C**.

## Desktop downloads

These packages include Python. The macOS builds require macOS 15 or later. Published builds can lag behind the workspace shown here. Run from source for the interface in this guide.

| System | Package | How to open |
| --- | --- | --- |
| Windows | [raugen-pdf.exe](https://images.raugen.com/raugen-open-source/raugen-pdf.exe) | Open the downloaded file |
| Linux | [raugen-pdf-linux](https://images.raugen.com/raugen-open-source/raugen-pdf-linux) | Make the file executable, then open it |
| Apple Silicon Mac | [raugen-pdf-macos-arm64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-arm64.dmg) | Open the disk image and drag **raugen-pdf** to Applications |
| Intel Mac | [raugen-pdf-macos-x86_64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-x86_64.dmg) | Open the disk image and drag **raugen-pdf** to Applications |

For Linux, run `chmod +x raugen-pdf-linux` and then `./raugen-pdf-linux` in the download directory.

## Files and formats

| Task | Formats |
| --- | --- |
| Open or insert | PDF, PNG, JPEG, WebP, GIF, BMP, TIFF, TXT, CSV |
| Deliver pages | Full PDF, selected PDF, one PDF per page in a ZIP |
| Render | PNG, JPG, animated GIF |
| Extract or present | TXT, Word (DOCX), Excel (XLSX), PowerPoint (PPTX) |

The local server accepts requests up to 200 MB including upload overhead. Text extraction needs a text layer. A scanned page can be rotated or exported as an image, but Find does not run OCR.

## Use the Python library

Rotate the first page of `brief.pdf` and write the entire document to a new file. Explicitly selecting one page keeps the rest in their original orientation.

```python
from raugen_pdf import Engine

pdf = Engine.from_path("brief.pdf")
pdf.select(pdf.pages[0].id)
pdf.rotate(90)
pdf.export_pdf("edited.pdf")
```

See the [library guide](docs/LIBRARY.md) for installation, additional examples and the API reference.

## Develop and test

From the repository root, run `make test` on macOS or Linux. With an activated Python environment on any platform, use the following commands.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

The [React interface](studio/app) runs on Next.js. To work on it, install Node.js 22.13 or later and use npm from the repository root.

```bash
npm ci --prefix studio
npm run typecheck --prefix studio
npm run build --prefix studio
```

For live editing, keep `python3 run.py --no-browser` running and start `npm run dev --prefix studio` in a second terminal. The [development server](http://127.0.0.1:3011/) forwards API calls to port 8771. The production build replaces [raugen_pdf/web](raugen_pdf/web) with the static interface. Test that build through `run.py` and commit the generated assets with the source changes.

[All documentation](docs/README.md) · [Apache 2.0 license](LICENSE) · Online studio · [PDF Editing Studio](https://raugen.com/ai-studio/pdf-editing-studio)
