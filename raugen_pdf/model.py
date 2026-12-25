"""In-memory document for the PDF Editing Studio."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from uuid import uuid4


def new_id() -> str:
    return uuid4().hex


@dataclass
class Source:
    id: str
    kind: str
    name: str
    data: bytes
    password: str | None = None
    page_sizes: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class Page:
    id: str
    source: str | None
    index: int
    width: float
    height: float
    rotation: int = 0


@dataclass
class Watermark:
    enabled: bool = False
    kind: str = "text"
    text: str = "CONFIDENTIAL"
    size: int = 48
    opacity: float = 0.25
    color: str = "#888888"
    diagonal: bool = True
    image_path: str | None = None
    image_scale: float = 0.4


@dataclass
class Numbers:
    enabled: bool = False
    position: str = "bottom-center"
    format: str = "n"
    start: int = 1
    size: int = 12


@dataclass
class PageLayout:
    size: str = "original"
    orientation: str = "auto"
    fit: str = "fit"
    margin: int = 0


@dataclass
class Mark:
    id: str
    kind: str
    pages: list[str]
    x: float = 0.78
    y: float = 0.86
    width: float = 0.22
    png: bytes = b""


@dataclass
class Snapshot:
    pages: list[Page]
    selected: list[str]
    current: str | None
    watermark: Watermark
    numbers: Numbers
    layout: PageLayout
    marks: list[Mark]
    file_name: str


class NeedPassword(Exception):
    def __init__(self, path: str):
        super().__init__(path)
        self.path = path


class StudioError(Exception):
    pass


PAGE_SIZES = {
    "original": (0.0, 0.0),
    "a4": (595.28, 841.89),
    "a3": (841.89, 1190.55),
    "a5": (419.53, 595.28),
    "letter": (612.0, 792.0),
    "legal": (612.0, 1008.0),
}

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
PDF_EXTS = {".pdf"}
OFFICE_EXTS = {".doc", ".docx", ".rtf", ".odt", ".xls", ".xlsx", ".ods", ".ppt", ".pptx", ".odp"}
EBOOK_EXTS = {".azw3", ".djvu", ".epub", ".mobi", ".pdb"}
TEXT_EXTS = {".txt", ".csv", ".html", ".htm"}


class StudioDocument:
    def __init__(self) -> None:
        self.sources: dict[str, Source] = {}
        self.pages: list[Page] = []
        self.selected: list[str] = []
        self.current: str | None = None
        self.watermark = Watermark()
        self.numbers = Numbers()
        self.layout = PageLayout()
        self.marks: list[Mark] = []
        self.file_name = "document"
        self.compression = "ebook"
        self.image_scale = 2
        self.gif_delay = 1000
        self._undo: list[Snapshot] = []
        self._redo: list[Snapshot] = []

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def snapshot(self) -> Snapshot:
        return Snapshot(
            pages=deepcopy(self.pages),
            selected=list(self.selected),
            current=self.current,
            watermark=deepcopy(self.watermark),
            numbers=deepcopy(self.numbers),
            layout=deepcopy(self.layout),
            marks=deepcopy(self.marks),
            file_name=self.file_name,
        )

    def restore(self, snap: Snapshot) -> None:
        self.pages = deepcopy(snap.pages)
        self.selected = list(snap.selected)
        self.current = snap.current
        self.watermark = deepcopy(snap.watermark)
        self.numbers = deepcopy(snap.numbers)
        self.layout = deepcopy(snap.layout)
        self.marks = deepcopy(snap.marks)
        self.file_name = snap.file_name

    def push(self) -> None:
        self._undo.append(self.snapshot())
        self._redo.clear()
        if len(self._undo) > 80:
            self._undo.pop(0)

    def undo(self) -> None:
        if not self._undo:
            return
        self._redo.append(self.snapshot())
        self.restore(self._undo.pop())

    def redo(self) -> None:
        if not self._redo:
            return
        self._undo.append(self.snapshot())
        self.restore(self._redo.pop())

    def clear(self) -> None:
        self.push()
        self.pages.clear()
        self.selected.clear()
        self.current = None
        self.marks.clear()
        self.file_name = "document"

    def page_by_id(self, page_id: str | None) -> Page | None:
        if not page_id:
            return None
        return next((page for page in self.pages if page.id == page_id), None)

    def targets(self) -> list[Page]:
        if self.selected:
            chosen = set(self.selected)
            return [page for page in self.pages if page.id in chosen]
        page = self.page_by_id(self.current)
        return [page] if page else []

    def select(self, page_id: str, mode: str = "single") -> None:
        ids = [page.id for page in self.pages]
        if page_id not in ids:
            return
        if mode == "toggle":
            if page_id in self.selected:
                self.selected = [item for item in self.selected if item != page_id]
            else:
                self.selected.append(page_id)
        elif mode == "range" and self.current in ids:
            start, end = sorted((ids.index(self.current), ids.index(page_id)))
            self.selected = ids[start : end + 1]
        else:
            self.selected = [page_id]
        self.current = page_id

    def select_all(self) -> None:
        self.selected = [page.id for page in self.pages]
        if self.pages and self.current not in self.selected:
            self.current = self.pages[0].id

    def add_pages(self, pages: list[Page], at: int | None = None) -> None:
        if not pages:
            return
        self.push()
        index = len(self.pages) if at is None else max(0, min(at, len(self.pages)))
        self.pages[index:index] = pages
        self.current = pages[0].id
        self.selected = [page.id for page in pages]

    def insert_blank(self) -> None:
        self.push()
        page = Page(new_id(), None, 0, 595.28, 841.89)
        index = len(self.pages)
        if self.current:
            index = next((i + 1 for i, item in enumerate(self.pages) if item.id == self.current), index)
        self.pages.insert(index, page)
        self.current = page.id
        self.selected = [page.id]

    def rotate(self, degrees: int) -> None:
        targets = {page.id for page in self.targets()}
        if not targets:
            return
        self.push()
        for page in self.pages:
            if page.id in targets:
                page.rotation = (page.rotation + degrees) % 360

    def remove(self) -> None:
        targets = {page.id for page in self.targets()}
        if not targets:
            return
        self.push()
        index = next((i for i, page in enumerate(self.pages) if page.id == self.current), 0)
        self.pages = [page for page in self.pages if page.id not in targets]
        self.marks = [
            Mark(mark.id, mark.kind, [pid for pid in mark.pages if pid not in targets], mark.x, mark.y, mark.width, mark.png)
            for mark in self.marks
            if any(pid not in targets for pid in mark.pages)
        ]
        if not self.pages:
            self.current = None
            self.selected = []
            return
        index = min(index, len(self.pages) - 1)
        self.current = self.pages[index].id
        self.selected = [self.current]

    def duplicate(self) -> None:
        targets = self.targets()
        if not targets:
            return
        self.push()
        clones = [Page(new_id(), page.source, page.index, page.width, page.height, page.rotation) for page in targets]
        last = max(self.pages.index(page) for page in targets)
        self.pages[last + 1 : last + 1] = clones
        self.selected = [page.id for page in clones]
        self.current = clones[0].id

    def move_by(self, delta: int) -> None:
        moving_ids = {page.id for page in self.targets()}
        if not moving_ids or not delta:
            return
        first = min(i for i, page in enumerate(self.pages) if page.id in moving_ids)
        before = sum(1 for page in self.pages[:first] if page.id not in moving_ids)
        dest = before + delta
        rest = [page for page in self.pages if page.id not in moving_ids]
        if dest < 0 or dest > len(rest):
            return
        self.move_to(dest, moving_ids)

    def move_to(self, dest: int, ids: set[str] | None = None) -> None:
        moving_ids = ids if ids is not None else {page.id for page in self.targets()}
        if not moving_ids:
            return
        moving = [page for page in self.pages if page.id in moving_ids]
        rest = [page for page in self.pages if page.id not in moving_ids]
        dest = max(0, min(dest, len(rest)))
        self.push()
        self.pages = rest[:dest] + moving + rest[dest:]

    def reverse(self) -> None:
        if len(self.pages) < 2:
            return
        self.push()
        if len(self.selected) > 1:
            chosen = set(self.selected)
            selected_pages = [page for page in self.pages if page.id in chosen]
            selected_pages.reverse()
            iterator = iter(selected_pages)
            self.pages = [next(iterator) if page.id in chosen else page for page in self.pages]
        else:
            self.pages.reverse()

    def display_size(self, page: Page) -> tuple[float, float]:
        if page.rotation % 180:
            return page.height, page.width
        return page.width, page.height
