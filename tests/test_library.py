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


def test_outline_and_clickable_marks_follow_range(tmp_path):
    from pypdf import PdfReader
    import pytest
    from raugen_pdf import StudioError

    doc = Engine()
    doc.insert_blank()
    doc.set_bookmark("Introduction")
    link = doc.add_link("https://example.com/read")
    doc.edit_mark(link, x=.4, y=.3, width=.2)
    doc.insert_blank()
    doc.set_bookmark("Appendix")
    out = tmp_path / "links.pdf"
    doc.export_pdf(str(out), page_range="2,1,1")
    reader = PdfReader(out)
    assert [entry.title for entry in reader.outline] == ["Appendix", "Introduction", "Introduction"]
    assert not reader.pages[0].get("/Annots")
    for page in reader.pages[1:]:
        assert page["/Annots"][0].get_object()["/A"]["/URI"] == "https://example.com/read"
    doc.remove_mark(link)
    assert not doc.document.marks
    doc.undo()
    assert doc.document.marks[0].x == .4
    for url in ("file:///etc", "javascript:foo", "https://", "http://a:b@abc.com"):
        with pytest.raises(StudioError):
            doc.add_link(url)
