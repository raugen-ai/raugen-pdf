# Raugen PDF for Python

Use `raugen_pdf` to run the same engine from a script without opening a browser. Install with Git and Python 3.11 or later in an activated virtual environment.

```bash
python -m pip install git+https://github.com/raugen-ai/raugen-pdf.git
```

For a checkout, use `python -m pip install -e .` in the repository root instead. Run the examples from a writable directory. Use distinct output names to preserve your originals.

## Assemble a brief and export a proof

Run this example from the repository root to use the [sample PDF](ui/studio-sample.pdf). Each page has an id. Select by id so an edit affects the intended page even after the page order changes.

```python
from raugen_pdf import Engine

pdf = Engine.from_path("docs/ui/studio-sample.pdf")
cover = pdf.pages[0].id
pdf.select(cover)
pdf.rotate(90)
pdf.export_pdf("cover.pdf", selected_only=True)
pdf.export_pdf("brief.pdf")
pdf.export_pdf("review.pdf", page_range="3-1, 2")
```

The first export contains one page. The second contains all three, including the rotated cover. The third uses one-based, inclusive ranges and preserves repeated pages. Passing both `page_range` and `selected_only=True` raises `StudioError`.

## Combine files and inspect their text

```python
from raugen_pdf import Engine

packet = Engine()
for path in ("cover.pdf", "brief.pdf"):
    packet.add_path(path)
print(len(packet.pages))
print(packet.extract_text()[:200])
packet.export_pdf("packet.pdf")
```

This produces four pages. Extracted text follows the source text layer and can differ from visual reading order. For image output, `export_images` also accepts WebP and TIFF. For a password-protected input, catch `NeedPassword` and retry with a known password using `Engine.from_path(path, password=password)`. Handle `StudioError` for invalid inputs. Module-level editing functions accept a `StudioDocument`, available as `pdf.document`.

## API reference

The table lists public imports and selected methods. See the [engine](../raugen_pdf/engine.py) for implementation details and [tests](../tests) for more examples.

| Name | What it does |
| --- | --- |
| `Engine` | Central PDF engine. Owns the open document and exposes open, edit, preview, and export |
| `Engine.from_path(path, password=None)` | Open a file and return an engine |
| `open_document(path, password=None)` | Open a PDF, image, text, or CSV file and return a `StudioDocument` |
| `StudioDocument` | In-memory document. Call `rotate(degrees)` to turn the selected pages |
| `add_path(doc, path, password=None, at=None)` | Add a file to an existing document |
| `extract_text(doc)` | Return the extracted text of every page |
| `export_pdf(doc, path, selected_only=False, *, page_range=None)` | Write the document as a PDF |
| `export_text(doc, path)` | Write the extracted text |
| `export_word(doc, path)` | Write a Word document from the extracted text |
| `export_images(doc, folder, fmt="png", selected_only=False)` | Write page images and return the file paths |
| `export_gif(doc, path, selected_only=False)` | Write the pages as a GIF |
| `pdf_to_excel(doc, path)` | Write tables, or page text, to an Excel workbook |
| `pdf_to_pptx(doc, path)` | Write each page as a PowerPoint slide image |
| `preview_page(doc, page, scale=1.5)` | Render one page to a Pillow image |
| `compress_pdf(doc, path)` | Attempt to reduce file size by rendering each page as an image |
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

[Studio guide](DESKTOP.md) · [Documentation index](README.md)

## Add bookmarks and links

```python
from raugen_pdf import Engine

doc = Engine()
doc.insert_blank()
doc.set_bookmark("Project notes")
link = doc.add_link("https://example.org/notes")
doc.edit_mark(link, x=0.5, y=0.2, width=0.3)
doc.export_pdf("notes.pdf")
doc.remove_mark(link)
```

`set_bookmark("")` clears the current title. `add_link` targets the selection and returns the mark ID. Coordinates use fractions of the output page. The clickable region is written to PDF only.
