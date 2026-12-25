# Use raugen-pdf from Python

Install the package, then import `raugen_pdf`. The distribution name is `raugen-pdf`. The import name uses an underscore because a hyphen is not valid in a Python module name.

```bash
pip install git+https://github.com/raugen-ai/raugen-pdf.git
```

From a local checkout:

```bash
make setup
```

Then import the package with `.venv/bin/python`.

Importing the package does not start the studio.

The local studio and other packages use the same `Engine`. Create one engine, open files into it, edit pages, and export.

```python
from raugen_pdf import Engine

pdf = Engine.from_path("report.pdf")
print(pdf.extract_text())
pdf.rotate(90)
pdf.export_pdf("rotated.pdf")
```

Merge files, then export:

```python
from raugen_pdf import Engine

pdf = Engine()
pdf.add_path("a.pdf")
pdf.add_path("b.pdf")
pdf.export_pdf("merged.pdf")
```

The earlier function API still works. `open_document` returns the engine's document, and the module functions take that document.

```python
from raugen_pdf import extract_text, export_pdf, open_document

doc = open_document("report.pdf")
print(extract_text(doc))
doc.rotate(90)
export_pdf(doc, "rotated.pdf")
```

Password-protected files raise `NeedPassword`. Other failures raise `StudioError`.

## API

| Name | What it does |
| --- | --- |
| `Engine` | Central PDF engine. Owns the open document and exposes open, edit, preview, and export |
| `Engine.from_path(path, password=None)` | Open a file and return an engine |
| `open_document(path, password=None)` | Open a PDF, image, text, or CSV file and return a `StudioDocument` |
| `StudioDocument` | In-memory document. Call `rotate(degrees)` to turn the selected pages |
| `add_path(doc, path, password=None, at=None)` | Add a file to an existing document |
| `extract_text(doc)` | Return the extracted text of every page |
| `export_pdf(doc, path, selected_only=False)` | Write the document as a PDF |
| `export_text(doc, path)` | Write the extracted text |
| `export_word(doc, path)` | Write a Word document from the extracted text |
| `export_images(doc, folder, fmt="png", selected_only=False)` | Write page images and return the file paths |
| `export_gif(doc, path, selected_only=False)` | Write the pages as a GIF |
| `pdf_to_excel(doc, path)` | Write tables, or page text, to an Excel workbook |
| `pdf_to_pptx(doc, path)` | Write each page as a PowerPoint slide image |
| `preview_page(doc, page, scale=1.5)` | Render one page to a Pillow image |
| `compress_pdf(doc, path)` | Write a smaller PDF by rendering each page as an image |
| `protect_pdf(doc, path, password)` | Write a password-protected PDF |
| `unlock_pdf(path, password, out)` | Write an unlocked copy of a PDF |
| `split_pages(doc, zip_path)` | Write each page as a PDF inside a zip file |
| `crop_pages(doc, margin)` | Shrink the selected pages by a margin in points |
| `redact_text(doc, query)` | Cover matching text and return the number of hits |
| `repair_pdf(doc, path)` | Rewrite the current document as a PDF |
| `convert_to_pdf(path)` | Convert a `.txt` or `.csv` file to a temporary PDF and return that path |
| `make_qr(text)` | Return a QR code as PNG bytes |
| `make_barcode(text, fmt="code128")` | Return a barcode as PNG bytes |
| `make_signature(text, color="#111827")` | Return a signature image as PNG bytes |
| `NeedPassword` | Raised when a PDF needs a password |
| `StudioError` | Raised when a file cannot be opened or written |
