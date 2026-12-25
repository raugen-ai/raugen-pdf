"""raugen-pdf desktop editor and PDF library.

Importing this package does not start the desktop window.
"""

from raugen_pdf.engine import (
    Engine,
    add_path,
    compress_pdf,
    convert_to_pdf,
    crop_pages,
    export_gif,
    export_images,
    export_pdf,
    export_text,
    export_word,
    extract_text,
    make_barcode,
    make_qr,
    make_signature,
    open_document,
    pdf_to_excel,
    pdf_to_pptx,
    preview_page,
    protect_pdf,
    redact_text,
    repair_pdf,
    split_pages,
    unlock_pdf,
)
from raugen_pdf.model import NeedPassword, StudioDocument, StudioError

__version__ = "0.1.0"

__all__ = [
    "Engine",
    "NeedPassword",
    "StudioDocument",
    "StudioError",
    "add_path",
    "compress_pdf",
    "convert_to_pdf",
    "crop_pages",
    "export_gif",
    "export_images",
    "export_pdf",
    "export_text",
    "export_word",
    "extract_text",
    "make_barcode",
    "make_qr",
    "make_signature",
    "open_document",
    "pdf_to_excel",
    "pdf_to_pptx",
    "preview_page",
    "protect_pdf",
    "redact_text",
    "repair_pdf",
    "split_pages",
    "unlock_pdf",
]
