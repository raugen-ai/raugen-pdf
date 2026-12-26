import subprocess
import sys
from pathlib import Path

from reportlab.pdfgen import canvas

from raugen_pdf import Engine, export_pdf, extract_text, open_document


def test_import_does_not_load_the_desktop_window() -> None:
    script = (
        "import sys, raugen_pdf; "
        "assert 'raugen_pdf.studio' not in sys.modules; "
        "assert 'raugen_pdf.server' not in sys.modules; "
        "from raugen_pdf import Engine, open_document, export_pdf"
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


def test_engine_opens_edits_and_exports(tmp_path: Path) -> None:
    source = tmp_path / "engine.pdf"
    page = canvas.Canvas(str(source))
    page.drawString(72, 720, "Engine")
    page.save()
    pdf = Engine.from_path(source)
    assert "Engine" in pdf.extract_text()
    pdf.rotate(90)
    assert pdf.document.pages[0].rotation == 90
    out = tmp_path / "engine-out.pdf"
    pdf.export_pdf(str(out))
    assert out.exists() and out.stat().st_size > 0


def test_export_ordered_ranges_and_reject_invalid_pages(tmp_path):
    import pytest
    from pypdf import PdfReader
    from raugen_pdf import StudioError

    source = tmp_path / "book.pdf"
    page = canvas.Canvas(str(source))
    for i in range(1, 5):
        page.drawString(72, 720, f"Page {i}")
        page.showPage()
    page.save()
    engine = Engine.from_path(source)
    original = list(engine.pages)
    out = tmp_path / "selected.pdf"
    engine.export_pdf(str(out), page_range="4-3, 1 - 2, 1")
    assert [p.extract_text().strip() for p in PdfReader(out).pages] == [
        "Page 4", "Page 3", "Page 1", "Page 2", "Page 1"
    ]
    assert engine.pages == original
    for invalid in ("", "1,", "0", "1-5", "-2", "three", "1--2"):
        with pytest.raises(StudioError):
            engine.export_pdf(str(out), page_range=invalid)
    with pytest.raises(StudioError):
        engine.export_pdf(str(out), selected_only=True, page_range="1")
