# Use raugen-pdf from Python

Install the package, then import `raugen_pdf`. The distribution name is `raugen-pdf`. The import name uses an underscore because a hyphen is not valid in a Python module name.

```bash
pip install git+https://github.com/raugen-ai/raugen-pdf.git
```

From a local checkout:

```bash
pip install -e .
```

Importing the package does not open the desktop window.

```python
from raugen_pdf import extract_text, export_pdf, open_document

doc = open_document("report.pdf")
print(extract_text(doc))
doc.rotate(90)
export_pdf(doc, "rotated.pdf")
```

Merge files, then export:

```python
from raugen_pdf import StudioDocument, add_path, export_pdf

doc = StudioDocument()
add_path(doc, "a.pdf")
add_path(doc, "b.pdf")
export_pdf(doc, "merged.pdf")
```

Other calls include `extract_text`, `export_images`, `export_word`, `pdf_to_excel`, `pdf_to_pptx`, `compress_pdf`, `protect_pdf`, `unlock_pdf`, `split_pages`, `crop_pages`, and `redact_text`. Password-protected files raise `NeedPassword`. Other failures raise `StudioError`.
