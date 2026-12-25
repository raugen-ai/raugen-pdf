import subprocess
import sys
from pathlib import Path

from reportlab.pdfgen import canvas

from raugen_pdf import export_pdf, extract_text, open_document


def test_import_does_not_load_the_desktop_window() -> None:
    script = (
        "import sys, raugen_pdf; "
        "assert 'raugen_pdf.studio' not in sys.modules; "
        "assert 'PySide6' not in sys.modules; "
        "from raugen_pdf import open_document, export_pdf"
    )
    subprocess.check_call([sys.executable, "-c", script])


def test_open_rotate_and_export(tmp_path: Path) -> None:
    source = tmp_path / "note.pdf"
    page = canvas.Canvas(str(source))
    page.drawString(72, 720, "Library")
    page.save()
    doc = open_document(source)
    assert "Library" in extract_text(doc)
    doc.rotate(90)
    out = tmp_path / "rotated.pdf"
    export_pdf(doc, str(out))
    assert out.exists() and out.stat().st_size > 0
