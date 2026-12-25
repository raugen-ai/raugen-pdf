"""PDF load, render, export, and conversion for the studio."""

from __future__ import annotations

import csv
import difflib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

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
    EBOOK_EXTS,
    IMAGE_EXTS,
    OFFICE_EXTS,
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


def _tool_dirs() -> list[Path]:
    dirs: list[Path] = []
    extra = os.environ.get("RAUGEN_PDF_TOOLS")
    if extra:
        dirs.extend(Path(part) for part in extra.split(os.pathsep) if part)
    home = Path.home()
    if sys.platform == "win32":
        program_files = [Path(os.environ.get("ProgramFiles", r"C:\Program Files"))]
        program_files_x86 = os.environ.get("ProgramFiles(x86)")
        if program_files_x86:
            program_files.append(Path(program_files_x86))
        for base in program_files:
            dirs.extend(
                [
                    base / "LibreOffice" / "program",
                    base / "Tesseract-OCR",
                    base / "Calibre2",
                    base / "gs",
                ]
            )
            gs_root = base / "gs"
            if gs_root.is_dir():
                dirs.extend(sorted(gs_root.glob("*/bin")))
    elif sys.platform == "darwin":
        dirs.extend(
            [
                Path("/Applications/LibreOffice.app/Contents/MacOS"),
                home / "Applications" / "LibreOffice.app" / "Contents" / "MacOS",
                Path("/Applications/calibre.app/Contents/MacOS"),
                home / "Applications" / "calibre.app" / "Contents" / "MacOS",
                Path("/opt/homebrew/bin"),
                Path("/usr/local/bin"),
                Path("/opt/local/bin"),
            ]
        )
    else:
        dirs.extend(
            [
                Path("/usr/bin"),
                Path("/usr/local/bin"),
                Path("/opt/libreoffice/program"),
                Path("/usr/lib/libreoffice/program"),
                Path("/opt/calibre"),
                Path("/snap/bin"),
            ]
        )
    exe_dir = Path(sys.executable).resolve().parent
    dirs.extend([exe_dir, exe_dir / "tools", exe_dir.parent / "tools", exe_dir.parent / "Resources" / "tools"])
    unique: list[Path] = []
    for directory in dirs:
        if directory not in unique:
            unique.append(directory)
    return unique


def which_tool(*names: str) -> str | None:
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    for directory in _tool_dirs():
        for name in names:
            candidate = directory / name
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
            if sys.platform == "win32":
                exe = directory / f"{name}.exe"
                if exe.is_file():
                    return str(exe)
    return None


def _existing_dirs(paths: list[Path]) -> list[str]:
    found: list[str] = []
    for path in paths:
        if path.is_dir():
            text = str(path)
            if text not in found:
                found.append(text)
    return found


def _ghostscript_lib(gs: str) -> str | None:
    binary = Path(gs).resolve()
    share_roots = [
        binary.parent.parent / "share" / "ghostscript",
        binary.parent.parent.parent / "share" / "ghostscript",
    ]
    parts: list[Path] = []
    for root in share_roots:
        if not root.is_dir():
            continue
        for version in sorted((item for item in root.iterdir() if item.is_dir()), reverse=True):
            init = version / "Resource" / "Init"
            if (init / "gs_init.ps").is_file():
                parts = [init, version / "lib", version / "Resource" / "Font", version / "Resource"]
                break
        if parts:
            break
    if not parts:
        lib = binary.parent.parent / "lib"
        if (lib / "gs_init.ps").is_file():
            parts = [lib, binary.parent.parent / "Resource", binary.parent.parent / "fonts"]
    found = _existing_dirs(parts)
    return os.pathsep.join(found) if found else None


def _tessdata_prefix(tesseract: str) -> str | None:
    binary = Path(tesseract).resolve()
    candidates = [
        binary.parent / "tessdata",
        binary.parent.parent / "tessdata",
        binary.parent.parent / "share" / "tessdata",
        binary.parent.parent / "share" / "tesseract-ocr" / "tessdata",
    ]
    share = binary.parent.parent / "share" / "tesseract-ocr"
    if share.is_dir():
        candidates.extend(sorted(share.glob("*/tessdata"), reverse=True))
    for candidate in candidates:
        if candidate.is_dir() and any(candidate.glob("*.traineddata")):
            return str(candidate)
    return None


def _tool_env() -> dict[str, str]:
    env = os.environ.copy()
    path_parts = _existing_dirs(_tool_dirs())
    for name in ("gs", "gswin64c", "gswin32c", "tesseract", "ocrmypdf", "libreoffice", "soffice", "ebook-convert"):
        found = which_tool(name)
        if found:
            directory = str(Path(found).resolve().parent)
            if directory not in path_parts:
                path_parts.insert(0, directory)
    current = env.get("PATH", "")
    env["PATH"] = os.pathsep.join([*path_parts, current] if current else path_parts)
    if not env.get("GS_LIB"):
        gs = which_tool("gs", "gswin64c", "gswin32c")
        lib = _ghostscript_lib(gs) if gs else None
        if lib:
            env["GS_LIB"] = lib
    if not env.get("TESSDATA_PREFIX"):
        tesseract = which_tool("tesseract")
        prefix = _tessdata_prefix(tesseract) if tesseract else None
        if prefix:
            env["TESSDATA_PREFIX"] = prefix
    return env


def _run_tool(command: list[str], failure: str, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, env=_tool_env())
    except subprocess.TimeoutExpired as exc:
        raise StudioError(f"{failure} The tool took too long.") from exc
    except OSError as exc:
        raise StudioError(f"{failure} {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise StudioError(detail or failure)
    return result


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
    if ext in OFFICE_EXTS | EBOOK_EXTS | TEXT_EXTS:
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


def export_pdf(doc: StudioDocument, path: str, selected_only: bool = False) -> None:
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


def compress_pdf(doc: StudioDocument, path: str, keep_text: bool = False) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "in.pdf"
        export_pdf(doc, str(source))
        gs = which_tool("gs", "gswin64c", "gswin32c")
        if gs:
            _run_tool(
                [gs, "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4", f"-dPDFSETTINGS=/{doc.compression}",
                 "-dNOPAUSE", "-dQUIET", "-dBATCH", "-dSAFER", f"-sOutputFile={path}", str(source)],
                "Ghostscript compression failed.",
            )
            return
        if keep_text:
            raise StudioError("Install Ghostscript to compress a PDF and keep selectable text.")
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
    if ext in TEXT_EXTS:
        out = out_dir / f"{path.stem}.pdf"
        if ext == ".csv":
            _csv_to_pdf(path, out)
        elif ext in {".html", ".htm"}:
            _html_to_pdf(path, out)
        else:
            _txt_to_pdf(path, out)
        return out
    office = which_tool("libreoffice", "soffice")
    ebook = which_tool("ebook-convert")
    if ext in EBOOK_EXTS and ebook:
        out = out_dir / f"{path.stem}.pdf"
        _run_tool([ebook, str(path), str(out)], "E-book conversion failed.")
        return out
    if ext == ".epub":
        if not office:
            raise StudioError("Install LibreOffice or Calibre to convert EPUB files.")
        html = _epub_to_html(path, out_dir / "epub")
        return _libreoffice_to_pdf(html, out_dir, office)
    if office and ext in OFFICE_EXTS | {".pdb"}:
        return _libreoffice_to_pdf(path, out_dir, office)
    if ext in EBOOK_EXTS:
        raise StudioError("Install Calibre to convert this e-book. EPUB and PalmDoc files can also use LibreOffice.")
    raise StudioError("Install LibreOffice to convert Office, HTML, or e-book files.")


def _xml_local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _extract_epub(path: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise StudioError("This EPUB file could not be opened.") from exc
    with archive:
        for info in archive.infolist():
            name = info.filename.replace("\\", "/")
            if not name or name.endswith("/"):
                continue
            target = (root / name).resolve()
            if root != target and root not in target.parents:
                raise StudioError("This e-book archive is not safe to open.")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)


def _epub_opf(extract_dir: Path) -> Path:
    container = extract_dir / "META-INF" / "container.xml"
    if not container.is_file():
        raise StudioError("This EPUB file is missing its package document.")
    try:
        tree = ET.parse(container)
    except ET.ParseError as exc:
        raise StudioError("This EPUB package document could not be read.") from exc
    for node in tree.iter():
        if _xml_local(node.tag) == "rootfile":
            full_path = node.get("full-path")
            if full_path:
                opf = (extract_dir / full_path).resolve()
                if extract_dir.resolve() in opf.parents or opf == extract_dir.resolve():
                    if opf.is_file():
                        return opf
    raise StudioError("This EPUB file is missing its package document.")


def _epub_spine(opf: Path, extract_dir: Path) -> list[Path]:
    try:
        tree = ET.parse(opf)
    except ET.ParseError as exc:
        raise StudioError("This EPUB package document could not be read.") from exc
    manifest: dict[str, str] = {}
    spine_ids: list[str] = []
    for node in tree.iter():
        name = _xml_local(node.tag)
        if name == "item" and node.get("id") and node.get("href"):
            manifest[node.get("id", "")] = node.get("href", "")
        elif name == "itemref" and node.get("idref"):
            spine_ids.append(node.get("idref", ""))
    files: list[Path] = []
    root = extract_dir.resolve()
    for item_id in spine_ids:
        href = manifest.get(item_id)
        if not href:
            continue
        chapter = (opf.parent / unquote(urlparse(href).path)).resolve()
        if root not in chapter.parents and chapter != root:
            continue
        if chapter.is_file():
            files.append(chapter)
    if not files:
        raise StudioError("This EPUB file has no readable chapters.")
    return files


_URL_ATTR = re.compile(r"""(?P<attr>\b(?:src|href|poster)\s*=\s*)(?P<quote>['"])(?P<url>.*?)(?P=quote)""", re.I)
_CSS_URL = re.compile(r"""url\(\s*(?P<quote>['"]?)(?P<url>[^'")]+)(?P=quote)\s*\)""", re.I)


def _absolute_ebook_url(url: str, base: Path) -> str:
    parsed = urlparse(url)
    if parsed.scheme or url.startswith("#") or url.startswith("//"):
        return url
    target = (base / unquote(parsed.path)).resolve()
    if not target.exists():
        return url
    uri = target.as_uri()
    if parsed.fragment:
        uri += f"#{parsed.fragment}"
    return uri


def _rewrite_ebook_html(html: str, base: Path) -> str:
    def replace_attr(match: re.Match[str]) -> str:
        url = _absolute_ebook_url(match.group("url"), base)
        return f"{match.group('attr')}{match.group('quote')}{url}{match.group('quote')}"

    def replace_css(match: re.Match[str]) -> str:
        url = _absolute_ebook_url(match.group("url"), base)
        quote = match.group("quote")
        return f"url({quote}{url}{quote})"

    return _CSS_URL.sub(replace_css, _URL_ATTR.sub(replace_attr, html))


def _html_body(html: str) -> str:
    match = re.search(r"<body\b[^>]*>(.*)</body>", html, re.I | re.S)
    return match.group(1) if match else html


def _epub_to_html(path: Path, dest: Path) -> Path:
    _extract_epub(path, dest)
    chapters = _epub_spine(_epub_opf(dest), dest)
    parts = [
        "<!DOCTYPE html>",
        '<html><head><meta charset="utf-8"><title>EPUB</title></head><body>',
    ]
    for chapter in chapters:
        html = chapter.read_text(encoding="utf-8", errors="replace")
        parts.append(_html_body(_rewrite_ebook_html(html, chapter.parent)))
    parts.append("</body></html>")
    out = dest / "book.html"
    out.write_text("\n".join(parts), encoding="utf-8")
    return out


def _libreoffice_to_pdf(path: Path, out_dir: Path, office: str) -> Path:
    profile = out_dir / "profile"
    profile.mkdir(exist_ok=True)
    env = _tool_env()
    env["LC_ALL"] = "C.UTF-8"
    try:
        result = subprocess.run(
            [office, "--headless", "--convert-to", "pdf", "--outdir", str(out_dir),
             f"-env:UserInstallation=file://{profile}", str(path)],
            capture_output=True, text=True, env=env, timeout=300,
        )
    except subprocess.TimeoutExpired as exc:
        raise StudioError("LibreOffice conversion took too long.") from exc
    produced = out_dir / f"{path.stem}.pdf"
    if result.returncode != 0 or not produced.exists():
        detail = (result.stderr or result.stdout or "").strip()
        raise StudioError(detail or "LibreOffice conversion failed.")
    return produced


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


def _html_to_pdf(path: Path, out: Path) -> None:
    office = which_tool("libreoffice", "soffice")
    if office:
        produced = _libreoffice_to_pdf(path, out.parent, office)
        if produced != out:
            produced.replace(out)
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    fallback = Path(tempfile.gettempdir(), "raugen-html.txt")
    fallback.write_text(text, encoding="utf-8")
    _txt_to_pdf(fallback, out)


def _ocr_tool() -> str:
    ocrmypdf = which_tool("ocrmypdf")
    tesseract = which_tool("tesseract")
    ghostscript = which_tool("gs", "gswin64c", "gswin32c")
    missing = []
    if not ocrmypdf:
        missing.append("OCRmyPDF")
    if not tesseract:
        missing.append("Tesseract")
    if not ghostscript:
        missing.append("Ghostscript")
    if missing:
        raise StudioError("Install " + ", ".join(missing) + " to make a searchable PDF or PDF/A.")
    return ocrmypdf


def run_ocr(doc: StudioDocument, path: str, language: str = "eng") -> None:
    ocrmypdf = _ocr_tool()
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "in.pdf"
        export_pdf(doc, str(source))
        _run_tool([ocrmypdf, "-l", language, "--force-ocr", str(source), path], "OCR failed.")


def run_pdfa(doc: StudioDocument, path: str, language: str = "eng") -> None:
    ocrmypdf = _ocr_tool()
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "in.pdf"
        export_pdf(doc, str(source))
        _run_tool(
            [ocrmypdf, "-l", language, "--skip-text", "--output-type", "pdfa-2", str(source), path],
            "PDF/A conversion failed.",
        )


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
