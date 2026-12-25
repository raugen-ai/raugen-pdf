from pathlib import Path

from PIL import Image
from reportlab.pdfgen import canvas

from raugen_pdf import engine
from raugen_pdf.model import StudioDocument


def _pdf(path: Path, text: str, pages: int = 1) -> Path:
    c = canvas.Canvas(str(path))
    for index in range(pages):
        c.drawString(72, 720, f"{text} {index + 1}")
        c.showPage()
    c.save()
    return path


def test_open_rotate_export(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "a.pdf", "Hello", 2)
    doc = StudioDocument()
    engine.add_path(doc, str(source))
    assert len(doc.pages) == 2
    doc.select(doc.pages[0].id)
    doc.rotate(90)
    assert doc.pages[0].rotation == 90
    out = tmp_path / "out.pdf"
    engine.export_pdf(doc, str(out))
    assert out.exists() and out.stat().st_size > 0


def test_merge_and_split(tmp_path: Path) -> None:
    doc = StudioDocument()
    engine.add_path(doc, str(_pdf(tmp_path / "a.pdf", "A")))
    engine.add_path(doc, str(_pdf(tmp_path / "b.pdf", "B")))
    assert len(doc.pages) == 2
    zipped = tmp_path / "pages.zip"
    engine.split_pages(doc, str(zipped))
    assert zipped.exists()


def test_watermark_and_numbers(tmp_path: Path) -> None:
    doc = StudioDocument()
    engine.add_path(doc, str(_pdf(tmp_path / "a.pdf", "Mark")))
    doc.watermark.enabled = True
    doc.numbers.enabled = True
    preview = engine.preview_page(doc, doc.pages[0], scale=1)
    assert preview.size[0] > 0
    out = tmp_path / "stamped.pdf"
    engine.export_pdf(doc, str(out))
    assert out.stat().st_size > 0


def test_image_to_pdf(tmp_path: Path) -> None:
    image = tmp_path / "photo.png"
    Image.new("RGB", (80, 60), "navy").save(image)
    doc = StudioDocument()
    engine.add_path(doc, str(image))
    assert len(doc.pages) == 1
    out = tmp_path / "photo.pdf"
    engine.export_pdf(doc, str(out))
    assert out.exists()


def test_text_and_word(tmp_path: Path) -> None:
    doc = StudioDocument()
    engine.add_path(doc, str(_pdf(tmp_path / "a.pdf", "ExtractMe")))
    text = engine.extract_text(doc)
    assert "ExtractMe" in text
    word = tmp_path / "a.docx"
    engine.export_word(doc, str(word))
    assert word.exists()


def test_compress_writes_pdf(tmp_path: Path) -> None:
    doc = StudioDocument()
    engine.add_path(doc, str(_pdf(tmp_path / "a.pdf", "CompressMe")))
    out = tmp_path / "compressed.pdf"
    engine.compress_pdf(doc, str(out))
    compressed = StudioDocument()
    engine.add_path(compressed, str(out))
    assert len(compressed.pages) == 1
    assert out.stat().st_size > 0


def test_text_and_csv_import(tmp_path: Path) -> None:
    text = tmp_path / "note.txt"
    text.write_text("TextImport", encoding="utf-8")
    doc = StudioDocument()
    engine.add_path(doc, str(text))
    assert "TextImport" in engine.extract_text(doc)

    table = tmp_path / "sheet.csv"
    table.write_text("name,value\nCsvImport,1\n", encoding="utf-8")
    csv_doc = StudioDocument()
    engine.add_path(csv_doc, str(table))
    assert "CsvImport" in engine.extract_text(csv_doc)


def test_office_html_and_ebook_are_unsupported(tmp_path: Path) -> None:
    from raugen_pdf.model import StudioError

    for name in ("note.docx", "sheet.xlsx", "deck.pptx", "page.html", "book.epub", "book.mobi"):
        source = tmp_path / name
        source.write_bytes(b"unused")
        doc = StudioDocument()
        try:
            engine.add_path(doc, str(source))
        except StudioError as exc:
            assert "Unsupported file type" in str(exc)
        else:
            raise AssertionError(f"{name} should be unsupported")
