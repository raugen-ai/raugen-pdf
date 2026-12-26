"""PDF load, render, export, and conversion for the studio."""

from __future__ import annotations

import csv
import difflib
import io
import re
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
from pypdf.annotations import Link

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import RectangleObject
from reportlab.lib.colors import Color, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from raugen_pdf.model import (
    IMAGE_EXTS,
    PAGE_SIZES,
    PDF_EXTS,
    TEXT_EXTS,
    Mark,
    NeedPassword,
    Page,
    Source,
    StudioDocument,
    StudioError,
    new_id,
)

POINTS_PER_MM = 72 / 25.4


def suffix(path: str | Path) -> str:
    return Path(path).suffix.lower()


def open_pdfium(data: bytes, password: str | None = None) -> pdfium.PdfDocument:
    try:
        return pdfium.PdfDocument(data, password=password or None)
    except Exception as exc:
        message = str(exc).lower()
        if "password" in message or "encrypt" in message:
            raise NeedPassword("pdf") from exc
        raise StudioError(f"Could not read this PDF: {exc}") from exc


def pdf_page_sizes(data: bytes, password: str | None = None) -> list[tuple[float, float]]:
    doc = open_pdfium(data, password)
    sizes = []
    for index in range(len(doc)):
        page = doc[index]
        width, height = page.get_size()
        sizes.append((float(width), float(height)))
    doc.close()
    return sizes


def load_image_pages(path: Path) -> tuple[bytes, list[tuple[float, float]], list[Image.Image]]:
    image = Image.open(path)
    frames: list[Image.Image] = []
    try:
        index = 0
        while True:
            image.seek(index)
            frames.append(ImageOps.exif_transpose(image.convert("RGB")))
            index += 1
    except EOFError:
        pass
    if not frames:
        frames = [ImageOps.exif_transpose(image.convert("RGB"))]
    sizes = [(frame.width * 0.75, frame.height * 0.75) for frame in frames]
    buffer = io.BytesIO()
    frames[0].save(buffer, format="PNG")
    return path.read_bytes(), sizes, frames


def open_document(path: str | Path, password: str | None = None) -> StudioDocument:
    """Open a PDF, image, text, or CSV file as a document."""
    return Engine.from_path(path, password).document


def add_path(doc: StudioDocument, path: str, password: str | None = None, at: int | None = None) -> None:
    file_path = Path(path)
    ext = file_path.suffix.lower()
    if ext in PDF_EXTS:
        data = file_path.read_bytes()
        try:
            sizes = pdf_page_sizes(data, password)
        except NeedPassword:
            raise NeedPassword(str(file_path)) from None
        source = Source(new_id(), "pdf", file_path.name, data, password, sizes)
        doc.sources[source.id] = source
        pages = [Page(new_id(), source.id, index, width, height) for index, (width, height) in enumerate(sizes)]
        doc.add_pages(pages, at)
        if doc.file_name == "document":
            doc.file_name = file_path.stem
        return
    if ext in IMAGE_EXTS:
        data, sizes, _frames = load_image_pages(file_path)
        source = Source(new_id(), "image", file_path.name, data, None, sizes)
        doc.sources[source.id] = source
        pages = [Page(new_id(), source.id, index, width, height) for index, (width, height) in enumerate(sizes)]
        doc.add_pages(pages, at)
        return
    if ext in TEXT_EXTS:
        converted = convert_to_pdf(file_path)
        add_path(doc, str(converted), at=at)
        return
    raise StudioError(f"Unsupported file type: {file_path.name}")


def render_source_page(doc: StudioDocument, page: Page, scale: float = 1.5) -> Image.Image:
    if page.source is None:
        width = max(1, int(page.width * scale))
        height = max(1, int(page.height * scale))
        return Image.new("RGB", (width, height), "white")
    source = doc.sources[page.source]
    if source.kind == "image":
        image = Image.open(io.BytesIO(source.data))
        try:
            image.seek(page.index)
        except EOFError:
            image.seek(0)
        frame = ImageOps.exif_transpose(image.convert("RGB"))
        if page.rotation:
            frame = frame.rotate(-page.rotation, expand=True)
        target = (max(1, int(page.width * scale)), max(1, int(page.height * scale)))
        if page.rotation % 180:
            target = (target[1], target[0])
        return frame.resize(target, Image.Resampling.LANCZOS)
    pdf = open_pdfium(source.data, source.password)
    pdf_page = pdf[page.index]
    bitmap = pdf_page.render(scale=scale, rotation=page.rotation)
    image = bitmap.to_pil().convert("RGB")
    pdf.close()
    return image


def _font(size: int) -> ImageFont.ImageFont:
    for name in ("DejaVuSans.ttf", "LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def format_number(fmt: str, number: int, total: int) -> str:
    if fmt == "n-of-total":
        return f"{number} / {total}"
    if fmt == "page-n":
        return f"Page {number}"
    if fmt == "page-n-of-total":
        return f"Page {number} of {total}"
    return str(number)


def preview_page(doc: StudioDocument, page: Page, scale: float = 1.5) -> Image.Image:
    image = render_source_page(doc, page, scale).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    width, height = image.size
    wm = doc.watermark
    if wm.enabled:
        if wm.kind == "image" and wm.image_path and Path(wm.image_path).exists():
            logo = Image.open(wm.image_path).convert("RGBA")
            logo_w = max(1, int(width * wm.image_scale))
            logo_h = max(1, int(logo.height * logo_w / max(1, logo.width)))
            logo = logo.resize((logo_w, logo_h), Image.Resampling.LANCZOS)
            if wm.opacity < 1:
                alpha = logo.split()[-1].point(lambda value: int(value * wm.opacity))
                logo.putalpha(alpha)
            overlay.alpha_composite(logo, ((width - logo_w) // 2, (height - logo_h) // 2))
        elif wm.text.strip():
            font = _font(max(10, int(wm.size * scale)))
            text = wm.text.strip()
            bbox = draw.textbbox((0, 0), text, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            stamp = Image.new("RGBA", (tw + 8, th + 8), (0, 0, 0, 0))
            color = wm.color.lstrip("#")
            rgb = tuple(int(color[i : i + 2], 16) for i in (0, 2, 4)) + (int(255 * wm.opacity),)
            ImageDraw.Draw(stamp).text((4, 4), text, fill=rgb, font=font)
            if wm.diagonal:
                stamp = stamp.rotate(30, expand=True)
            overlay.alpha_composite(stamp, ((width - stamp.width) // 2, (height - stamp.height) // 2))
    if doc.numbers.enabled:
        position = doc.pages.index(page) if page in doc.pages else 0
        label = format_number(doc.numbers.format, doc.numbers.start + position, doc.numbers.start + len(doc.pages) - 1)
        font = _font(max(8, int(doc.numbers.size * scale)))
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        margin = int(24 * scale)
        vertical, horizontal = doc.numbers.position.split("-")
        x = margin if horizontal == "left" else width - tw - margin if horizontal == "right" else (width - tw) // 2
        y = margin if vertical == "top" else height - th - margin
        draw.text((x, y), label, fill=(51, 51, 51, 255), font=font)
    for mark in doc.marks:
        if page.id not in mark.pages or not mark.png:
            continue
        stamp = Image.open(io.BytesIO(mark.png)).convert("RGBA")
        mark_w = max(8, int(width * mark.width))
        mark_h = max(8, int(stamp.height * mark_w / max(1, stamp.width)))
        stamp = stamp.resize((mark_w, mark_h), Image.Resampling.LANCZOS)
        overlay.alpha_composite(stamp, (int(mark.x * width - mark_w / 2), int(mark.y * height - mark_h / 2)))
    return Image.alpha_composite(image, overlay).convert("RGB")


def _blank_pdf(width: float, height: float) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(width, height))
    c.setFillColor(white)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.save()
    return buffer.getvalue()


def _image_pdf(image: Image.Image, width: float, height: float) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(width, height))
    rgb = image.convert("RGB")
    img_buf = io.BytesIO()
    rgb.save(img_buf, format="JPEG", quality=90)
    img_buf.seek(0)
    c.drawImage(ImageReader(img_buf), 0, 0, width=width, height=height)
    c.save()
    return buffer.getvalue()


def _page_pdf_bytes(doc: StudioDocument, page: Page) -> bytes:
    if page.source is None:
        return _blank_pdf(page.width, page.height)
    source = doc.sources[page.source]
    if source.kind == "image":
        image = render_source_page(doc, Page(page.id, page.source, page.index, page.width, page.height, 0), scale=2)
        return _image_pdf(image, page.width, page.height)
    reader = PdfReader(io.BytesIO(source.data))
    if reader.is_encrypted:
        reader.decrypt(source.password or "")
    writer = PdfWriter()
    writer.add_page(reader.pages[page.index])
    if page.rotation:
        writer.pages[0].rotate(page.rotation)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _layout_size(page: Page, layout) -> tuple[float, float, float, float, float, float]:
    margin = float(layout.margin)
    src_w, src_h = page.width, page.height
    if page.rotation % 180:
        src_w, src_h = src_h, src_w
    if layout.size == "original":
        return src_w + 2 * margin, src_h + 2 * margin, margin, margin, src_w, src_h
    paper_w, paper_h = PAGE_SIZES[layout.size]
    landscape = layout.orientation == "landscape" or (layout.orientation == "auto" and src_w > src_h)
    page_w, page_h = (paper_h, paper_w) if landscape else (paper_w, paper_h)
    inner_w, inner_h = max(1.0, page_w - 2 * margin), max(1.0, page_h - 2 * margin)
    if layout.fit == "fill":
        scale = max(page_w / src_w, page_h / src_h)
    elif layout.fit == "actual":
        scale = 1.0
    else:
        scale = min(inner_w / src_w, inner_h / src_h)
    draw_w, draw_h = src_w * scale, src_h * scale
    return page_w, page_h, (page_w - draw_w) / 2, (page_h - draw_h) / 2, draw_w, draw_h


def _stamp_overlay(width: float, height: float, doc: StudioDocument, page: Page, position: int, total: int) -> bytes | None:
    if not (doc.watermark.enabled or doc.numbers.enabled or any(page.id in mark.pages for mark in doc.marks)):
        return None
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(width, height))
    wm = doc.watermark
    if wm.enabled:
        c.saveState()
        c.setFillColor(Color(*_hex_rgb(wm.color), alpha=wm.opacity))
        if wm.kind == "image" and wm.image_path and Path(wm.image_path).exists():
            logo = Image.open(wm.image_path)
            logo_w = width * wm.image_scale
            logo_h = logo.height * logo_w / max(1, logo.width)
            c.translate(width / 2, height / 2)
            if wm.diagonal:
                c.rotate(30)
            c.drawImage(wm.image_path, -logo_w / 2, -logo_h / 2, logo_w, logo_h, mask="auto")
        elif wm.text.strip():
            c.setFont("Helvetica-Bold", wm.size)
            c.translate(width / 2, height / 2)
            if wm.diagonal:
                c.rotate(30)
            c.drawCentredString(0, 0, wm.text.strip())
        c.restoreState()
    if doc.numbers.enabled:
        label = format_number(doc.numbers.format, doc.numbers.start + position, doc.numbers.start + total - 1)
        c.setFillColor(Color(0.2, 0.2, 0.2))
        c.setFont("Helvetica", doc.numbers.size)
        vertical, horizontal = doc.numbers.position.split("-")
        margin = 24
        y = height - margin - doc.numbers.size if vertical == "top" else margin
        if horizontal == "left":
            c.drawString(margin, y, label)
        elif horizontal == "right":
            c.drawRightString(width - margin, y, label)
        else:
            c.drawCentredString(width / 2, y, label)
    for mark in doc.marks:
        if page.id not in mark.pages or not mark.png:
            continue
        stamp = Image.open(io.BytesIO(mark.png))
        mark_w = width * mark.width
        mark_h = stamp.height * mark_w / max(1, stamp.width)
        x = mark.x * width - mark_w / 2
        y = height - mark.y * height - mark_h / 2
        c.drawImage(ImageReader(io.BytesIO(mark.png)), x, y, mark_w, mark_h, mask="auto")
    c.save()
    return buffer.getvalue()


def _hex_rgb(value: str) -> tuple[float, float, float]:
    color = value.lstrip("#")
    return tuple(int(color[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def _range_pages(doc: StudioDocument, spec: str) -> list[Page]:
    """Resolve one-based numbers and inclusive spans in the requested order."""
    if not isinstance(spec, str) or len(spec) > 2048:
        raise StudioError("Use a page list of up to 2,048 characters.")
    pages = []
    for token in spec.split(","):
        match = re.fullmatch(r"\s*([0-9]{1,9})(?:\s*-\s*([0-9]{1,9}))?\s*", token)
        if not match:
            raise StudioError("Enter pages separated by commas, such as 1, 3-5, 2.")
        first = int(match[1])
        last = int(match[2] or match[1])
        if not (1 <= first <= len(doc.pages) and 1 <= last <= len(doc.pages)):
            raise StudioError(f"Choose page numbers from 1 to {len(doc.pages)}.")
        if len(pages) + abs(last - first) + 1 > 10_000:
            raise StudioError("A custom range can contain up to 10,000 output pages.")
        step = 1 if last >= first else -1
        pages.extend(doc.pages[n - 1] for n in range(first, last + step, step))
    return pages


def export_pdf(doc: StudioDocument, path: str, selected_only: bool = False, *, page_range: str | None = None) -> None:
    if page_range is not None and selected_only:
        raise StudioError("Choose either a page range or the current selection.")
    if page_range is not None:
        pages = _range_pages(doc, page_range)
    else:
        pages = doc.targets() if selected_only else list(doc.pages)
    if not pages:
        raise StudioError("Open a file first.")
    writer = PdfWriter()
    total = len(pages)
    for position, page in enumerate(pages):
        raw = _page_pdf_bytes(doc, page)
        reader = PdfReader(io.BytesIO(raw))
        src = reader.pages[0]
        page_w, page_h, x, y, draw_w, draw_h = _layout_size(page, doc.layout)
        src_w, src_h = float(src.mediabox.width), float(src.mediabox.height)
        if doc.layout.size == "original" and doc.layout.margin == 0 and abs(src_w - page_w) < 1 and abs(src_h - page_h) < 1:
            writer.add_page(src)
        else:
            writer.add_blank_page(page_w, page_h)
            dest = writer.pages[-1]
            dest.merge_transformed_page(src, Transformation().scale(draw_w / src_w, draw_h / src_h).translate(x, y))
        overlay = _stamp_overlay(page_w, page_h, doc, page, position, total)
        if overlay:
            writer.pages[-1].merge_page(PdfReader(io.BytesIO(overlay)).pages[0])
        if page.bookmark:
            writer.add_outline_item(title=page.bookmark, page_number=position)
        for mark in doc.marks:
            if mark.url and page.id in mark.pages:
                with Image.open(io.BytesIO(mark.png)) as badge:
                    w = mark.width * page_w
                    h = badge.height * w / badge.width
                cx, cy = mark.x * page_w, (1 - mark.y) * page_h
                writer.add_annotation(position, Link(
                    rect=(cx - w/2, cy - h/2, cx + w/2, cy + h/2), url=mark.url,
                ))
    with open(path, "wb") as handle:
        writer.write(handle)


def export_images(doc: StudioDocument, folder: str, fmt: str = "png", selected_only: bool = False) -> list[str]:
    pages = doc.targets() if selected_only else list(doc.pages)
    if not pages:
        raise StudioError("Open a file first.")
    Path(folder).mkdir(parents=True, exist_ok=True)
    written = []
    scale = float(doc.image_scale)
    for index, page in enumerate(pages, start=1):
        image = preview_page(doc, page, scale=scale)
        ext = "jpg" if fmt == "jpg" else fmt
        out = str(Path(folder) / f"{doc.file_name}-{index}.{ext}")
        save_fmt = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP", "tiff": "TIFF"}[fmt]
        image.save(out, format=save_fmt, quality=90)
        written.append(out)
    return written


def export_gif(doc: StudioDocument, path: str, selected_only: bool = False) -> None:
    pages = doc.targets() if selected_only else list(doc.pages)
    if not pages:
        raise StudioError("Open a file first.")
    frames = [preview_page(doc, page, scale=1.2) for page in pages]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=doc.gif_delay, loop=0)


def extract_text(doc: StudioDocument) -> str:
    chunks = []
    for index, page in enumerate(doc.pages, start=1):
        if page.source is None:
            chunks.append(f"--- Page {index} ---\n")
            continue
        source = doc.sources[page.source]
        if source.kind != "pdf":
            chunks.append(f"--- Page {index} ---\n")
            continue
        pdf = open_pdfium(source.data, source.password)
        textpage = pdf[page.index].get_textpage()
        chunks.append(f"--- Page {index} ---\n{textpage.get_text_bounded()}\n")
        pdf.close()
    return "\n".join(chunks)


def export_text(doc: StudioDocument, path: str) -> None:
    Path(path).write_text(extract_text(doc), encoding="utf-8")


def export_word(doc: StudioDocument, path: str) -> None:
    from docx import Document

    document = Document()
    document.add_heading(doc.file_name, level=1)
    for block in extract_text(doc).split("--- Page "):
        text = block.strip()
        if not text:
            continue
        document.add_paragraph(text)
    document.save(path)


def split_pages(doc: StudioDocument, zip_path: str) -> None:
    if not doc.pages:
        raise StudioError("Open a file first.")
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for index, page in enumerate(doc.pages, start=1):
                single = StudioDocument()
                single.sources = doc.sources
                single.pages = [page]
                single.watermark = doc.watermark
                single.numbers = doc.numbers
                single.layout = doc.layout
                single.marks = doc.marks
                single.file_name = doc.file_name
                out = Path(tmp) / f"{doc.file_name}-{index}.pdf"
                export_pdf(single, str(out))
                archive.write(out, out.name)


def compress_pdf(doc: StudioDocument, path: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "in.pdf"
        export_pdf(doc, str(source))
        dpi = {"screen": 72, "ebook": 120, "printer": 150, "prepress": 220, "default": 140}.get(doc.compression, 120)
        quality = {"screen": 45, "ebook": 65, "printer": 80, "prepress": 90, "default": 70}.get(doc.compression, 65)
        pdf = open_pdfium(source.read_bytes())
        images = []
        for index in range(len(pdf)):
            images.append(pdf[index].render(scale=dpi / 72).to_pil().convert("RGB"))
        pdf.close()
        if not images:
            raise StudioError("Nothing to compress.")
        images[0].save(path, save_all=True, append_images=images[1:], quality=quality)


def convert_to_pdf(path: Path) -> Path:
    ext = path.suffix.lower()
    out_dir = Path(tempfile.mkdtemp(prefix="raugen-studio-"))
    if ext not in TEXT_EXTS:
        raise StudioError(f"Unsupported file type: {path.name}")
    out = out_dir / f"{path.stem}.pdf"
    if ext == ".csv":
        _csv_to_pdf(path, out)
    else:
        _txt_to_pdf(path, out)
    return out


def _txt_to_pdf(path: Path, out: Path) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    c = canvas.Canvas(str(out), pagesize=A4)
    width, height = A4
    y = height - 54
    c.setFont("Helvetica", 11)
    for line in text.splitlines() or [""]:
        if y < 54:
            c.showPage()
            c.setFont("Helvetica", 11)
            y = height - 54
        c.drawString(54, y, line[:110])
        y -= 14
    c.save()


def _csv_to_pdf(path: Path, out: Path) -> None:
    rows = list(csv.reader(path.open(encoding="utf-8", errors="replace")))
    c = canvas.Canvas(str(out), pagesize=A4)
    width, height = A4
    y = height - 48
    c.setFont("Helvetica", 9)
    for row in rows:
        if y < 48:
            c.showPage()
            c.setFont("Helvetica", 9)
            y = height - 48
        c.drawString(36, y, " | ".join(row)[:120])
        y -= 12
    c.save()


def pdf_to_docx_layout(doc: StudioDocument, path: str) -> None:
    export_word(doc, path)


def pdf_to_excel(doc: StudioDocument, path: str) -> None:
    import pdfplumber
    from openpyxl import Workbook

    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "in.pdf"
        export_pdf(doc, str(source))
        book = Workbook()
        book.remove(book.active)
        with pdfplumber.open(source) as pdf:
            for index, page in enumerate(pdf.pages, start=1):
                sheet = book.create_sheet(f"Page {index}")
                tables = page.extract_tables() or []
                if tables:
                    row_no = 1
                    for table in tables:
                        for row in table:
                            for col, value in enumerate(row, start=1):
                                sheet.cell(row_no, col, value or "")
                            row_no += 1
                        row_no += 1
                else:
                    sheet.cell(1, 1, page.extract_text() or "")
        book.save(path)


def pdf_to_pptx(doc: StudioDocument, path: str) -> None:
    from pptx import Presentation
    from pptx.util import Emu, Inches

    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    blank = deck.slide_layouts[6]
    with tempfile.TemporaryDirectory() as tmp:
        for index, page in enumerate(doc.pages):
            image = preview_page(doc, page, scale=1.6)
            img_path = Path(tmp) / f"{index}.png"
            image.save(img_path)
            slide = deck.slides.add_slide(blank)
            slide.shapes.add_picture(str(img_path), Emu(0), Emu(0), width=deck.slide_width, height=deck.slide_height)
    deck.save(path)


def protect_pdf(doc: StudioDocument, path: str, password: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "in.pdf"
        export_pdf(doc, str(source))
        reader = PdfReader(str(source))
        writer = PdfWriter()
        writer.append(reader)
        writer.encrypt(password, algorithm="AES-256")
        with open(path, "wb") as handle:
            writer.write(handle)


def unlock_pdf(path: str, password: str, out: str) -> None:
    reader = PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(password):
        raise StudioError("Wrong password.")
    writer = PdfWriter()
    writer.append(reader)
    with open(out, "wb") as handle:
        writer.write(handle)


def repair_pdf(doc: StudioDocument, path: str) -> None:
    export_pdf(doc, path)


def crop_pages(doc: StudioDocument, margin: float) -> None:
    if not doc.pages:
        return
    doc.push()
    for page in doc.targets() or doc.pages:
        page.width = max(36, page.width - 2 * margin)
        page.height = max(36, page.height - 2 * margin)


def redact_text(doc: StudioDocument, query: str) -> int:
    if not query.strip():
        raise StudioError("Enter the text to redact.")
    hits = 0
    doc.push()
    for page in doc.pages:
        if page.source is None:
            continue
        source = doc.sources[page.source]
        if source.kind != "pdf":
            continue
        pdf = open_pdfium(source.data, source.password)
        textpage = pdf[page.index].get_textpage()
        searcher = textpage.search(query, match_case=False)
        image = render_source_page(doc, Page(page.id, page.source, page.index, page.width, page.height, 0), scale=2)
        draw = ImageDraw.Draw(image)
        scale_x = image.width / page.width
        scale_y = image.height / page.height
        while True:
            match = searcher.get_next()
            if not match:
                break
            start, count = match
            boxes = [textpage.get_charbox(start + offset) for offset in range(count)]
            if not boxes:
                continue
            left = min(box[0] for box in boxes) * scale_x
            right = max(box[2] for box in boxes) * scale_x
            bottom = min(box[1] for box in boxes)
            top = max(box[3] for box in boxes)
            y0 = image.height - top * scale_y
            y1 = image.height - bottom * scale_y
            draw.rectangle((left, y0, right, y1), fill="black")
            hits += 1
        pdf.close()
        if hits:
            data = _image_pdf(image, page.width, page.height)
            new_source = Source(new_id(), "pdf", source.name, data, None, [(page.width, page.height)])
            doc.sources[new_source.id] = new_source
            page.source = new_source.id
            page.index = 0
            page.rotation = 0
    return hits


def compare_text(left: StudioDocument, right_path: str) -> str:
    other = StudioDocument()
    add_path(other, right_path)
    return "\n".join(difflib.unified_diff(
        extract_text(left).splitlines(),
        extract_text(other).splitlines(),
        fromfile=left.file_name,
        tofile=Path(right_path).name,
        lineterm="",
    )) or "The extracted text is the same."


def difference_image(left: Image.Image, right: Image.Image) -> Image.Image:
    right = right.resize(left.size, Image.Resampling.LANCZOS)
    diff = ImageChops.difference(left.convert("RGB"), right.convert("RGB"))
    mask = diff.convert("L").point(lambda value: 180 if value > 18 else 0)
    overlay = left.convert("RGBA")
    red = Image.new("RGBA", left.size, (239, 68, 68, 0))
    red.putalpha(mask)
    return Image.alpha_composite(overlay, red).convert("RGB")


def make_qr(text: str) -> bytes:
    import qrcode

    image = qrcode.make(text or " ").convert("RGBA")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def make_barcode(text: str, fmt: str = "code128") -> bytes:
    import barcode
    from barcode.writer import ImageWriter

    klass = barcode.get_barcode_class(fmt)
    buffer = io.BytesIO()
    klass(text, writer=ImageWriter()).write(buffer)
    return buffer.getvalue()


def make_signature(text: str, color: str = "#111827") -> bytes:
    image = Image.new("RGBA", (720, 240), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = _font(72)
    draw.text((24, 70), text or "Signed", fill=color, font=font)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class Engine:
    """Central PDF engine used by the desktop studio and other packages."""

    def __init__(self, document: StudioDocument | None = None) -> None:
        self.document = document if document is not None else StudioDocument()

    @classmethod
    def from_path(cls, path: str | Path, password: str | None = None) -> Engine:
        engine = cls()
        engine.add_path(path, password)
        return engine

    @property
    def pages(self):
        return self.document.pages

    @property
    def current(self) -> str | None:
        return self.document.current

    @property
    def selected(self) -> list[str]:
        return self.document.selected

    @property
    def file_name(self) -> str:
        return self.document.file_name

    @property
    def can_undo(self) -> bool:
        return self.document.can_undo

    @property
    def can_redo(self) -> bool:
        return self.document.can_redo

    def add_path(self, path: str | Path, password: str | None = None, at: int | None = None) -> None:
        add_path(self.document, str(path), password, at)

    def clear(self) -> None:
        self.document.clear()

    def undo(self) -> None:
        self.document.undo()

    def redo(self) -> None:
        self.document.redo()

    def select(self, page_id: str, mode: str = "single") -> None:
        self.document.select(page_id, mode)

    def select_all(self) -> None:
        self.document.select_all()

    def deselect(self) -> None:
        self.document.selected = []

    def set_selection(self, page_ids: list[str]) -> None:
        ids = [page.id for page in self.document.pages]
        chosen = [page_id for page_id in page_ids if page_id in ids]
        if not chosen:
            return
        self.document.selected = chosen
        self.document.current = chosen[-1]

    def rotate(self, degrees: int) -> None:
        self.document.rotate(degrees)

    def duplicate(self) -> None:
        self.document.duplicate()

    def remove(self) -> None:
        self.document.remove()

    def move_by(self, delta: int) -> None:
        self.document.move_by(delta)

    def move_to(self, dest: int) -> None:
        self.document.move_to(dest)

    def reverse(self) -> None:
        self.document.reverse()

    def insert_blank(self) -> None:
        self.document.insert_blank()

    def reorder(self, page_ids: list[str]) -> None:
        by_id = {page.id: page for page in self.document.pages}
        if not page_ids or any(page_id not in by_id for page_id in page_ids):
            return
        if [page.id for page in self.document.pages] == page_ids:
            return
        self.document.push()
        self.document.pages = [by_id[page_id] for page_id in page_ids]

    def show_page(self, delta: int):
        if not self.document.pages:
            return None
        current = next((i for i, item in enumerate(self.document.pages) if item.id == self.document.current), 0)
        current = max(0, min(len(self.document.pages) - 1, current + delta))
        page = self.document.pages[current]
        self.document.current = page.id
        self.document.selected = [page.id]
        return page

    def page_by_id(self, page_id: str | None):
        return self.document.page_by_id(page_id)

    def current_page(self):
        return self.document.page_by_id(self.document.current)

    def display_size(self, page: Page) -> tuple[float, float]:
        return self.document.display_size(page)

    def set_watermark(self, **fields) -> None:
        for key, value in fields.items():
            setattr(self.document.watermark, key, value)

    def set_numbers(self, **fields) -> None:
        for key, value in fields.items():
            setattr(self.document.numbers, key, value)

    def set_layout(self, **fields) -> None:
        for key, value in fields.items():
            setattr(self.document.layout, key, value)

    def set_compression(self, value: str) -> None:
        self.document.compression = value

    def set_image_scale(self, value: int) -> None:
        self.document.image_scale = int(value)

    def set_bookmark(self, title: str) -> None:
        """Set or clear the current page's outline entry."""
        page = self.current_page()
        if page is None:
            raise StudioError("Open a page first.")
        if not isinstance(title, str) or len(title) > 160 or not title.isprintable() and title:
            raise StudioError("Use a single line of up to 160 characters.")
        if page.bookmark != title.strip():
            self.document.push()
            page.bookmark = title.strip()

    def add_link(self, url: str) -> str:
        """Add a clickable host badge to the target pages."""
        try:
            parsed = urlsplit(url)
            host = parsed.hostname
            valid = (parsed.scheme in {"http", "https"} and host and not parsed.username
                     and not parsed.password and url.isascii() and url.isprintable()
                     and " " not in url and "\\" not in url and len(url) <= 2048)
            if not valid or parsed.port == 0:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise StudioError("Enter a complete HTTP or HTTPS URL without credentials.") from None
        label = host if len(host) <= 42 else host[:39] + "..."
        font = _font(28)
        badge = Image.new("RGBA", (int(font.getlength(label)) + 36, 56), "#185ca4")
        ImageDraw.Draw(badge).text((18, 28), label, font=font, fill="white", anchor="lm")
        png = io.BytesIO()
        badge.save(png, "PNG")
        self.place_mark("link", png.getvalue())
        mark = self.document.marks[-1]
        mark.url, mark.x, mark.y = url, .22, .86
        return mark.id

    def edit_mark(self, mark_id: str, *, x: float, y: float, width: float) -> None:
        mark = self._mark(mark_id)
        if any(type(n) not in (int, float) or not 0 <= n <= 1 for n in (x, y, width)) or width == 0:
            raise StudioError("Use page fractions from 0 to 1 and a positive width.")
        self.document.push()
        mark.x, mark.y, mark.width = x, y, width

    def remove_mark(self, mark_id: str) -> None:
        mark = self._mark(mark_id)
        self.document.push()
        self.document.marks.remove(mark)

    def _mark(self, mark_id: str) -> Mark:
        for mark in self.document.marks:
            if mark.id == mark_id:
                return mark
        raise StudioError("Choose an existing studio annotation.")

    def place_mark(self, kind: str, png: bytes) -> None:
        pages = [page.id for page in self.document.targets()] or (
            [self.document.current] if self.document.current else []
        )
        if not pages:
            raise StudioError("Select a page first.")
        self.document.push()
        self.document.marks.append(Mark(new_id(), kind, pages, png=png))

    def add_signature(self, text: str) -> None:
        self.place_mark("signature", make_signature(text or "Signed"))

    def add_qr(self, text: str) -> None:
        self.place_mark("qr", make_qr(text or "https://raugen.com"))

    def add_barcode(self, text: str, fmt: str = "code128") -> None:
        self.place_mark("barcode", make_barcode(text or "RAUGEN", fmt))

    def preview_page(self, page: Page | None = None, scale: float = 1.5) -> Image.Image:
        target = page or self.current_page()
        if target is None:
            raise StudioError("Open a file first.")
        return preview_page(self.document, target, scale)

    def preview_path(self, path: str | Path, index: int, scale: float = 1.5) -> Image.Image:
        other = StudioDocument()
        add_path(other, str(path))
        if index < 0 or index >= len(other.pages):
            raise StudioError("That page is not in the comparison file.")
        return preview_page(other, other.pages[index], scale)

    def extract_text(self) -> str:
        return extract_text(self.document)

    def export_pdf(self, path: str, selected_only: bool = False, *, page_range: str | None = None) -> None:
        export_pdf(self.document, path, selected_only, page_range=page_range)

    def export_images(self, folder: str, fmt: str = "png", selected_only: bool = False) -> list[str]:
        return export_images(self.document, folder, fmt, selected_only)

    def export_gif(self, path: str, selected_only: bool = False) -> None:
        export_gif(self.document, path, selected_only)

    def export_text(self, path: str) -> None:
        export_text(self.document, path)

    def export_word(self, path: str) -> None:
        export_word(self.document, path)

    def export_excel(self, path: str) -> None:
        pdf_to_excel(self.document, path)

    def export_pptx(self, path: str) -> None:
        pdf_to_pptx(self.document, path)

    def split_pages(self, zip_path: str) -> None:
        split_pages(self.document, zip_path)

    def compress_pdf(self, path: str) -> None:
        compress_pdf(self.document, path)

    def protect_pdf(self, path: str, password: str) -> None:
        protect_pdf(self.document, path, password)

    def repair_pdf(self, path: str) -> None:
        repair_pdf(self.document, path)

    def crop_pages(self, margin: float) -> None:
        crop_pages(self.document, margin)

    def redact_text(self, query: str) -> int:
        return redact_text(self.document, query)

    def compare_text(self, right_path: str) -> str:
        return compare_text(self.document, right_path)

    @staticmethod
    def unlock_pdf(path: str, password: str, out: str) -> None:
        unlock_pdf(path, password, out)
