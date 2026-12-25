from pathlib import Path

from reportlab.pdfgen import canvas

from raugen_pdf.server import StudioApp


def _pdf(path: Path, text: str, pages: int = 1) -> Path:
    pdf = canvas.Canvas(str(path))
    for index in range(pages):
        pdf.drawString(72, 720, f"{text} {index + 1}")
        pdf.showPage()
    pdf.save()
    return path


def test_studio_opens_rotates_and_previews(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "pages.pdf", "Studio", 2)
    app = StudioApp()
    state = app.open_files([(source.name, source.read_bytes())], None, False)
    assert len(state["pages"]) == 2
    assert state["file_name"] == "pages"
    first = state["pages"][0]["id"]
    app.action({"op": "select", "id": first})
    rotated = app.action({"op": "rotate", "degrees": 90})
    assert rotated["pages"][0]["rotation"] == 90
    preview = app.preview(first, 0.4)
    assert preview.startswith(b"\x89PNG")
    exported, mime = app.export_file("pdf")
    assert mime == "application/pdf"
    assert exported.exists() and exported.stat().st_size > 0


def test_studio_search_text(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "note.pdf", "FindMe", 1)
    app = StudioApp()
    app.open_files([(source.name, source.read_bytes())], None, False)
    assert "FindMe" in app.engine.extract_text()
