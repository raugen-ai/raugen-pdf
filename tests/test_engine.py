import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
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


def test_compress_keeps_text_when_ghostscript_is_available(tmp_path: Path) -> None:
    if not engine.which_tool("gs", "gswin64c", "gswin32c"):
        return
    doc = StudioDocument()
    engine.add_path(doc, str(_pdf(tmp_path / "a.pdf", "KeepText")))
    out = tmp_path / "compressed.pdf"
    engine.compress_pdf(doc, str(out))
    compressed = StudioDocument()
    engine.add_path(compressed, str(out))
    assert "KeepText" in engine.extract_text(compressed)


def _epub(path: Path, text: str) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        stored = zipfile.ZipInfo("mimetype")
        stored.compress_type = zipfile.ZIP_STORED
        archive.writestr(stored, "application/epub+zip")
        archive.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
""",
        )
        archive.writestr(
            "OEBPS/content.opf",
            """<?xml version="1.0"?>
<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="bookid" version="2.0">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>Sample</dc:title>
    <dc:language>en</dc:language>
    <dc:identifier id="bookid">sample-book</dc:identifier>
  </metadata>
  <manifest>
    <item id="chapter" href="chapter.xhtml" media-type="application/xhtml+xml"/>
  </manifest>
  <spine>
    <itemref idref="chapter"/>
  </spine>
</package>
""",
        )
        archive.writestr(
            "OEBPS/chapter.xhtml",
            f"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml"><body><p>{text}</p></body></html>
""",
        )
    return path


def test_office_html_and_ocr_when_tools_are_available(tmp_path: Path) -> None:
    from docx import Document
    from openpyxl import Workbook
    from pptx import Presentation

    office = engine.which_tool("libreoffice", "soffice")
    ebook = engine.which_tool("ebook-convert")
    if office:
        document = Document()
        document.add_paragraph("OfficeImport")
        source = tmp_path / "note.docx"
        document.save(source)
        doc = StudioDocument()
        engine.add_path(doc, str(source))
        assert "OfficeImport" in engine.extract_text(doc)

        book = Workbook()
        book.active["A1"] = "SheetImport"
        sheet = tmp_path / "sheet.xlsx"
        book.save(sheet)
        sheet_doc = StudioDocument()
        engine.add_path(sheet_doc, str(sheet))
        assert "SheetImport" in engine.extract_text(sheet_doc)

        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[5])
        slide.shapes.title.text = "SlideImport"
        slides = tmp_path / "deck.pptx"
        deck.save(slides)
        slide_doc = StudioDocument()
        engine.add_path(slide_doc, str(slides))
        assert "SlideImport" in engine.extract_text(slide_doc)

        html = tmp_path / "note.html"
        html.write_text("<html><body><h1>HtmlImport</h1></body></html>", encoding="utf-8")
        html_doc = StudioDocument()
        engine.add_path(html_doc, str(html))
        assert "HtmlImport" in engine.extract_text(html_doc)
        assert "<h1>" not in engine.extract_text(html_doc)

    if office or ebook:
        source = _epub(tmp_path / "book.epub", "EbookImport")
        ebook_doc = StudioDocument()
        engine.add_path(ebook_doc, str(source))
        assert "EbookImport" in engine.extract_text(ebook_doc)

    if engine.which_tool("ocrmypdf") and engine.which_tool("tesseract") and engine.which_tool("gs", "gswin64c", "gswin32c"):
        image = Image.new("RGB", (900, 280), "white")
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 72)
        except OSError:
            font = ImageFont.load_default()
        draw.text((48, 90), "HELLO", fill="black", font=font)
        scan = tmp_path / "scan.png"
        image.save(scan)
        scanned = StudioDocument()
        engine.add_path(scanned, str(scan))
        ocr_out = tmp_path / "ocr.pdf"
        engine.run_ocr(scanned, str(ocr_out))
        ocr_doc = StudioDocument()
        engine.add_path(ocr_doc, str(ocr_out))
        assert "HELLO" in engine.extract_text(ocr_doc)
        pdfa_out = tmp_path / "pdfa.pdf"
        engine.run_pdfa(scanned, str(pdfa_out))
        pdfa_doc = StudioDocument()
        engine.add_path(pdfa_doc, str(pdfa_out))
        assert len(pdfa_doc.pages) == 1
