"""Local HTTP server for the raugen-pdf Next.js studio."""

from __future__ import annotations

import io
import json
import mimetypes
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from raugen_pdf.engine import Engine
from raugen_pdf.model import NeedPassword, StudioError

PRODUCT = "raugen-pdf"
DEFAULT_PORT = 8771


def web_directory() -> Path:
    packaged = Path(__file__).resolve().parent / "web"
    if (packaged / "index.html").is_file():
        return packaged
    built = Path(__file__).resolve().parents[1] / "studio" / "out"
    if (built / "index.html").is_file():
        return built
    raise StudioError("The studio UI is missing. Build it with npm run build --prefix studio.")


def _json(data) -> bytes:
    return json.dumps(data).encode("utf-8")


def _page_state(engine: Engine) -> dict:
    doc = engine.document
    pages = []
    for page in doc.pages:
        source = doc.sources.get(page.source) if page.source else None
        width, height = engine.display_size(page)
        pages.append(
            {
                "id": page.id,
                "index": page.index,
                "width": width,
                "height": height,
                "rotation": page.rotation,
                "bookmark": page.bookmark,
                "source": source.name if source else "Blank page",
            }
        )
    watermark = doc.watermark
    numbers = doc.numbers
    layout = doc.layout
    return {
        "file_name": doc.file_name,
        "can_undo": doc.can_undo,
        "can_redo": doc.can_redo,
        "current": doc.current,
        "selected": list(doc.selected),
        "pages": pages,
        "marks": [dict(id=m.id, kind=m.kind, url=m.url, x=m.x, y=m.y, width=m.width,
                       count=len(m.pages)) for m in doc.marks if doc.current in m.pages],
        "sources": len(doc.sources),
        "watermark": {
            "enabled": watermark.enabled,
            "kind": watermark.kind,
            "text": watermark.text,
            "size": watermark.size,
            "opacity": watermark.opacity,
            "color": watermark.color,
            "diagonal": watermark.diagonal,
        },
        "numbers": {
            "enabled": numbers.enabled,
            "position": numbers.position,
            "format": numbers.format,
            "start": numbers.start,
            "size": numbers.size,
        },
        "layout": {
            "size": layout.size,
            "orientation": layout.orientation,
            "fit": layout.fit,
            "margin": layout.margin,
        },
        "compression": doc.compression,
        "image_scale": doc.image_scale,
    }


def _parse_multipart(handler: BaseHTTPRequestHandler) -> tuple[dict[str, str], list[tuple[str, bytes]]]:
    content_type = handler.headers.get("Content-Type", "")
    if "boundary=" not in content_type:
        raise StudioError("Expected a file upload.")
    boundary = content_type.split("boundary=", 1)[1].strip().encode("utf-8")
    length = int(handler.headers.get("Content-Length", "0"))
    if length <= 0 or length > 200_000_000:
        raise StudioError("The upload is empty or too large.")
    body = handler.rfile.read(length)
    fields: dict[str, str] = {}
    files: list[tuple[str, bytes]] = []
    for part in body.split(b"--" + boundary):
        if not part or part in {b"--", b"--\r\n", b"\r\n"}:
            continue
        if part.startswith(b"--"):
            continue
        header, _, data = part.partition(b"\r\n\r\n")
        if not _:
            continue
        data = data.rstrip(b"\r\n")
        disposition = ""
        for line in header.decode("utf-8", "replace").split("\r\n"):
            if line.lower().startswith("content-disposition:"):
                disposition = line
        name = ""
        filename = ""
        for item in disposition.split(";"):
            item = item.strip()
            if item.startswith("name="):
                name = item.split("=", 1)[1].strip('"')
            elif item.startswith("filename="):
                filename = item.split("=", 1)[1].strip('"')
        if filename:
            files.append((Path(filename).name, data))
        elif name:
            fields[name] = data.decode("utf-8", "replace")
    return fields, files


class StudioApp:
    def __init__(self) -> None:
        self.engine = Engine()
        self.lock = threading.Lock()
        self.folder = Path(tempfile.mkdtemp(prefix="raugen-pdf-"))
        self.compare_path: Path | None = None

    def save_upload(self, name: str, data: bytes) -> Path:
        safe = Path(name).name or "upload.bin"
        path = self.folder / safe
        stem, suffix = path.stem, path.suffix
        index = 1
        while path.exists():
            path = self.folder / f"{stem}-{index}{suffix}"
            index += 1
        path.write_bytes(data)
        return path

    def state(self) -> dict:
        return _page_state(self.engine)

    def open_files(self, files: list[tuple[str, bytes]], password: str | None, insert: bool) -> dict:
        if not files:
            raise StudioError("Choose a file to open.")
        if not insert:
            self.engine.clear()
            self.compare_path = None
        for name, data in files:
            path = self.save_upload(name, data)
            try:
                self.engine.add_path(path, password or None)
            except NeedPassword as exc:
                raise NeedPassword(name) from exc
        return self.state()

    def action(self, payload: dict) -> dict:
        op = payload.get("op")
        engine = self.engine
        if op == "select":
            engine.select(str(payload.get("id")), str(payload.get("mode") or "single"))
        elif op == "set_selection":
            engine.set_selection([str(item) for item in payload.get("ids") or []])
        elif op == "select_all":
            engine.select_all()
        elif op == "deselect":
            engine.deselect()
        elif op == "rotate":
            engine.rotate(int(payload.get("degrees") or 90))
        elif op == "duplicate":
            engine.duplicate()
        elif op == "remove":
            engine.remove()
        elif op == "move_by":
            engine.move_by(int(payload.get("delta") or 0))
        elif op == "move_to":
            engine.move_to(int(payload.get("dest") or 0))
        elif op == "reverse":
            engine.reverse()
        elif op == "insert_blank":
            engine.insert_blank()
        elif op == "reorder":
            engine.reorder([str(item) for item in payload.get("ids") or []])
        elif op == "show_page":
            engine.show_page(int(payload.get("delta") or 0))
        elif op == "undo":
            engine.undo()
        elif op == "redo":
            engine.redo()
        elif op == "clear":
            engine.clear()
            self.compare_path = None
        elif op == "watermark":
            engine.set_watermark(**{key: payload[key] for key in payload if key != "op"})
        elif op == "numbers":
            engine.set_numbers(**{key: payload[key] for key in payload if key != "op"})
        elif op == "layout":
            engine.set_layout(**{key: payload[key] for key in payload if key != "op"})
        elif op == "compression":
            engine.set_compression(str(payload.get("value") or "medium"))
        elif op == "image_scale":
            engine.set_image_scale(int(payload.get("value") or 100))
        elif op == "bookmark":
            engine.set_bookmark(payload.get("title"))
        elif op == "link":
            engine.add_link(payload.get("url"))
        elif op == "edit_mark":
            engine.edit_mark(payload.get("id"), x=payload.get("x"), y=payload.get("y"), width=payload.get("width"))
        elif op == "remove_mark":
            engine.remove_mark(payload.get("id"))
        elif op == "signature":
            engine.add_signature(str(payload.get("text") or "Signed"))
        elif op == "qr":
            engine.add_qr(str(payload.get("text") or "https://raugen.com"))
        elif op == "barcode":
            engine.add_barcode(str(payload.get("text") or "RAUGEN"), str(payload.get("format") or "code128"))
        elif op == "crop":
            engine.crop_pages(float(payload.get("margin") or 18))
        elif op == "redact":
            hits = engine.redact_text(str(payload.get("query") or ""))
            state = self.state()
            state["message"] = f"Redacted {hits} match{'es' if hits != 1 else ''}."
            return state
        elif op == "repair":
            path = self.folder / f"{engine.file_name}-repaired.pdf"
            engine.repair_pdf(str(path))
            engine.clear()
            engine.add_path(path)
        else:
            raise StudioError("Unknown studio action.")
        return self.state()

    def preview(self, page_id: str, scale: float) -> bytes:
        page = self.engine.page_by_id(page_id)
        if page is None:
            raise StudioError("That page is not in the document.")
        image = self.engine.preview_page(page, scale)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    def compare_preview(self, index: int, scale: float) -> bytes:
        if self.compare_path is None:
            raise StudioError("Open a comparison PDF first.")
        image = self.engine.preview_path(self.compare_path, index, scale)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    def export_file(self, kind: str, selected_only: bool = False, page_range: str | None = None) -> tuple[Path, str]:
        name = self.engine.file_name or "document"
        if kind == "pdf":
            suffix = "-pages" if page_range is not None else ""
            path = self.folder / f"{name}{suffix}.pdf"
            self.engine.export_pdf(str(path), selected_only, page_range=page_range)
            return path, "application/pdf"
        if kind in {"png", "jpg", "jpeg", "webp", "tiff"}:
            folder = self.folder / f"{name}-images"
            folder.mkdir(exist_ok=True)
            written = self.engine.export_images(str(folder), "jpg" if kind == "jpeg" else kind, selected_only)
            if len(written) == 1:
                path = Path(written[0])
                mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
                return path, mime
            archive = self.folder / f"{name}-images.zip"
            import zipfile

            with zipfile.ZipFile(archive, "w") as zipped:
                for item in written:
                    zipped.write(item, Path(item).name)
            return archive, "application/zip"
        if kind == "gif":
            path = self.folder / f"{name}.gif"
            self.engine.export_gif(str(path), selected_only)
            return path, "image/gif"
        if kind == "txt":
            path = self.folder / f"{name}.txt"
            self.engine.export_text(str(path))
            return path, "text/plain"
        if kind == "docx":
            path = self.folder / f"{name}.docx"
            self.engine.export_word(str(path))
            return path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if kind == "xlsx":
            path = self.folder / f"{name}.xlsx"
            self.engine.export_excel(str(path))
            return path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if kind == "pptx":
            path = self.folder / f"{name}.pptx"
            self.engine.export_pptx(str(path))
            return path, "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        if kind == "zip":
            path = self.folder / f"{name}-pages.zip"
            self.engine.split_pages(str(path))
            return path, "application/zip"
        if kind == "compressed":
            path = self.folder / f"{name}-compressed.pdf"
            self.engine.compress_pdf(str(path))
            return path, "application/pdf"
        if kind == "protected":
            raise StudioError("Protect needs a password.")
        raise StudioError("Unknown export.")

    def protect(self, password: str) -> Path:
        path = self.folder / f"{self.engine.file_name}-protected.pdf"
        self.engine.protect_pdf(str(path), password)
        return path

    def unlock(self, name: str, data: bytes, password: str) -> Path:
        source = self.save_upload(name, data)
        path = self.folder / f"{source.stem}-unlocked.pdf"
        Engine.unlock_pdf(str(source), password, str(path))
        return path


def make_handler(app: StudioApp, port: int, web: Path):
    addresses = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _host_ok(self) -> bool:
            hosts = self.headers.get_all("Host", [])
            return len(hosts) == 1 and hosts[0].lower() in addresses

        def _send(self, status: int, body: bytes, mime: str, filename: str | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _error(self, status: int, message: str) -> None:
            self._send(status, _json({"error": message}), "application/json; charset=utf-8")

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            if not self._host_ok():
                return self._error(404, "Not found")
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            query = parse_qs(parsed.query, keep_blank_values=True)
            try:
                if path == "/api/app":
                    return self._send(200, _json({"product": PRODUCT, "port": port}), "application/json; charset=utf-8")
                if path == "/api/state":
                    with app.lock:
                        return self._send(200, _json(app.state()), "application/json; charset=utf-8")
                if path == "/api/text":
                    with app.lock:
                        text = app.engine.extract_text() if app.engine.pages else ""
                    return self._send(200, _json({"text": text}), "application/json; charset=utf-8")
                if path.startswith("/api/preview/"):
                    page_id = path.removeprefix("/api/preview/")
                    scale = float((query.get("scale") or ["1.4"])[0])
                    with app.lock:
                        body = app.preview(page_id, scale)
                    return self._send(200, body, "image/png")
                if path == "/api/compare":
                    index = int((query.get("index") or ["0"])[0])
                    scale = float((query.get("scale") or ["1.2"])[0])
                    with app.lock:
                        body = app.compare_preview(index, scale)
                    return self._send(200, body, "image/png")
                if path == "/api/export":
                    kind = (query.get("kind") or ["pdf"])[0]
                    selected = (query.get("selected") or ["0"])[0] == "1"
                    with app.lock:
                        file_path, mime = app.export_file(kind, selected, query.get("pages", [None])[0])
                        body = file_path.read_bytes()
                    return self._send(200, body, mime, file_path.name)
                return self._static(path)
            except StudioError as exc:
                return self._error(400, str(exc))
            except Exception as exc:
                return self._error(500, str(exc))

        def do_POST(self):
            if not self._host_ok():
                return self._error(404, "Not found")
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            try:
                if path == "/api/open":
                    fields, files = _parse_multipart(self)
                    with app.lock:
                        state = app.open_files(files, fields.get("password"), fields.get("insert") == "1")
                    return self._send(200, _json(state), "application/json; charset=utf-8")
                if path == "/api/compare":
                    _fields, files = _parse_multipart(self)
                    if not files:
                        raise StudioError("Choose a PDF to compare.")
                    with app.lock:
                        app.compare_path = app.save_upload(files[0][0], files[0][1])
                    return self._send(200, _json({"ok": True}), "application/json; charset=utf-8")
                if path == "/api/action":
                    length = int(self.headers.get("Content-Length", "0"))
                    payload = json.loads(self.rfile.read(length) or b"{}")
                    with app.lock:
                        state = app.action(payload)
                    return self._send(200, _json(state), "application/json; charset=utf-8")
                if path == "/api/protect":
                    length = int(self.headers.get("Content-Length", "0"))
                    payload = json.loads(self.rfile.read(length) or b"{}")
                    with app.lock:
                        file_path = app.protect(str(payload.get("password") or ""))
                        body = file_path.read_bytes()
                    return self._send(200, body, "application/pdf", file_path.name)
                if path == "/api/unlock":
                    fields, files = _parse_multipart(self)
                    if not files:
                        raise StudioError("Choose a PDF to unlock.")
                    with app.lock:
                        file_path = app.unlock(files[0][0], files[0][1], fields.get("password") or "")
                        body = file_path.read_bytes()
                    return self._send(200, body, "application/pdf", file_path.name)
                return self._error(404, "Not found")
            except NeedPassword as exc:
                return self._send(401, _json({"error": "password", "file": str(exc)}), "application/json; charset=utf-8")
            except StudioError as exc:
                return self._error(400, str(exc))
            except Exception as exc:
                return self._error(500, str(exc))

        def _static(self, path: str) -> None:
            relative = "index.html" if path in {"", "/"} else path.lstrip("/")
            target = (web / relative).resolve()
            if not str(target).startswith(str(web.resolve())):
                return self._error(404, "Not found")
            if target.is_dir():
                target = target / "index.html"
            if not target.is_file():
                fallback = web / "index.html"
                if fallback.is_file() and not path.startswith("/api/"):
                    target = fallback
                else:
                    return self._error(404, "Not found")
            mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if target.suffix == ".js":
                mime = "text/javascript"
            self._send(200, target.read_bytes(), mime)

    return Handler


def serve(port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    web = web_directory().resolve()
    app = StudioApp()
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app, port, web))
    return server
