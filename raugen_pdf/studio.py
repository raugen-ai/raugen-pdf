"""Qt desktop PDF editor."""

from __future__ import annotations

import io
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor, QDragEnterEvent, QDropEvent, QIcon, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from raugen_pdf import engine
from raugen_pdf.model import IMAGE_EXTS, Mark, NeedPassword, StudioDocument, StudioError, new_id

STYLE = """
QMainWindow, QWidget { background: #09090b; color: #e4e4e7; font-size: 12px; }
QMenuBar { background: #09090b; border-bottom: 1px solid #27272a; padding: 2px 6px; }
QMenuBar::item { padding: 4px 10px; color: #d4d4d8; }
QMenuBar::item:selected { background: #27272a; color: white; }
QMenu { background: #18181b; border: 1px solid #3f3f46; padding: 4px 0; }
QMenu::item { padding: 5px 18px; }
QMenu::item:selected { background: #4f46e5; color: white; }
QToolBar { background: #18181b; border-bottom: 1px solid #27272a; spacing: 4px; padding: 4px 8px; }
QToolButton { background: transparent; color: #d4d4d8; border: 0; padding: 5px 6px; border-radius: 4px; }
QToolButton:hover { background: #27272a; color: white; }
QToolButton:checked { background: #27272a; color: white; }
QPushButton { background: #09090b; color: #d4d4d8; border: 1px solid #27272a; border-radius: 4px; padding: 5px 8px; }
QPushButton:hover { border-color: #3f3f46; color: white; }
QPushButton#primary { background: #4f46e5; color: white; border: 0; font-weight: 600; padding: 6px 12px; }
QPushButton#primary:hover { background: #6366f1; }
QPushButton#primary:disabled { background: #312e81; color: #a1a1aa; }
QLineEdit, QComboBox, QSpinBox, QTextEdit { background: #09090b; color: #e4e4e7; border: 1px solid #27272a; border-radius: 4px; padding: 3px 6px; }
QListWidget { background: #18181b; border: 0; }
QListWidget::item { padding: 6px; }
QListWidget::item:selected { background: #1e1b4b; color: #e0e7ff; border: 1px solid #6366f1; }
QTabWidget::pane { border: 0; }
QTabBar::tab { background: transparent; color: #71717a; padding: 7px 8px; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: white; border-bottom: 2px solid #6366f1; }
QStatusBar { background: #09090b; color: #71717a; border-top: 1px solid #27272a; }
QScrollArea { border: 0; background: #09090b; }
QSplitter::handle { background: #27272a; }
QLabel#muted { color: #71717a; }
QLabel#title { color: white; font-weight: 700; }
QSlider::groove:horizontal { height: 4px; background: #27272a; }
QSlider::handle:horizontal { width: 12px; background: #6366f1; margin: -5px 0; border-radius: 6px; }
"""

def pixmap_from_image(image) -> QPixmap:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="PNG")
    pixmap = QPixmap()
    pixmap.loadFromData(buffer.getvalue(), "PNG")
    return pixmap


def icon_from_image(image) -> QIcon:
    pixmap = pixmap_from_image(image)
    icon = QIcon()
    for mode in (QIcon.Mode.Normal, QIcon.Mode.Disabled, QIcon.Mode.Active, QIcon.Mode.Selected):
        icon.addPixmap(pixmap, mode)
    return icon


IMPORTS = [
    ("JPEG", "Images (*.jpg *.jpeg)"),
    ("PNG", "Images (*.png)"),
    ("TXT", "Text (*.txt)"),
    ("CSV", "CSV (*.csv)"),
    ("HTML", "HTML (*.html *.htm)"),
    ("Word", "Word (*.doc *.docx *.rtf *.odt)"),
    ("Excel", "Excel (*.xls *.xlsx *.ods)"),
    ("PowerPoint", "PowerPoint (*.ppt *.pptx *.odp)"),
    ("E-book", "E-books (*.epub *.mobi *.azw3 *.djvu *.pdb)"),
]


class JobThread(QThread):
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self) -> None:
        try:
            self.done.emit(self.fn() or "Done.")
        except Exception as exc:
            self.failed.emit(str(exc) or traceback.format_exc())


class PageViewer(QScrollArea):
    dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setWidgetResizable(True)
        self.label = QLabel("Drop PDFs, images, or Office files here\nor click Open")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setObjectName("muted")
        self.label.setMinimumSize(480, 360)
        wrap = QWidget()
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(self.label, alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        layout.addStretch()
        self.setWidget(wrap)

    def show_image(self, pixmap: QPixmap | None, empty_text: str) -> None:
        if pixmap is None:
            self.label.setPixmap(QPixmap())
            self.label.setText(empty_text)
            self.label.setMinimumSize(480, 360)
            return
        self.label.setText("")
        self.label.setPixmap(pixmap)
        self.label.setMinimumSize(pixmap.size())

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.dropped.emit(paths)


class StudioWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.doc = StudioDocument()
        self.zoom = 1.0
        self.fit_width = True
        self.compare_path: str | None = None
        self.highlight = True
        self.job: JobThread | None = None
        self.setWindowTitle("raugen-pdf")
        self.resize(1360, 860)
        self.setMinimumSize(1100, 700)
        self.setAcceptDrops(True)
        self._build_menus()
        self._build_toolbar()
        self._build_body()
        self._build_status()
        self.refresh()

    def _act(self, text: str, slot, shortcut: str | None = None, checkable: bool = False) -> QAction:
        action = QAction(text, self)
        action.triggered.connect(slot)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.setCheckable(checkable)
        return action

    def _build_menus(self) -> None:
        bar = self.menuBar()
        bar.setNativeMenuBar(False)
        brand = QWidget()
        row = QHBoxLayout(brand)
        row.setContentsMargins(8, 0, 12, 0)
        row.setSpacing(6)
        mark = QLabel()
        mark.setFixedSize(14, 14)
        mark.setStyleSheet("background:#ef4444; border-radius:4px;")
        title = QLabel("raugen-pdf")
        title.setObjectName("title")
        title.setMinimumWidth(title.sizeHint().width())
        row.addWidget(mark)
        row.addWidget(title)
        self.brand = brand
        brand.setMinimumWidth(brand.sizeHint().width())
        bar.setCornerWidget(self.brand, Qt.Corner.TopLeftCorner)

        file_menu = bar.addMenu("File")
        file_menu.addAction(self._act("Open PDFs, images or Office files…", self.open_files, "Ctrl+O"))
        file_menu.addSeparator()
        file_menu.addAction(self._act("Export PDF", self.export_pdf, "Ctrl+S"))
        file_menu.addAction(self._act("Export selected pages…", lambda: self.export_pdf(True)))
        file_menu.addAction(self._act("Split into single pages", self.split_pages))
        file_menu.addAction(self._act("Export compressed PDF", self.export_compressed))
        file_menu.addSeparator()
        file_menu.addAction(self._act("Close document", self.close_document))

        edit = bar.addMenu("Edit")
        edit.addAction(self._act("Undo", self.undo, "Ctrl+Z"))
        edit.addAction(self._act("Redo", self.redo, "Ctrl+Shift+Z"))
        edit.addSeparator()
        edit.addAction(self._act("Select all pages", self.select_all, "Ctrl+A"))
        edit.addAction(self._act("Deselect", self.deselect, "Esc"))
        edit.addSeparator()
        edit.addAction(self._act("Duplicate pages", self.duplicate, "Ctrl+D"))
        edit.addAction(self._act("Delete pages", self.delete_pages, "Del"))

        page = bar.addMenu("Page")
        page.addAction(self._act("Rotate right", lambda: self.rotate(90), "R"))
        page.addAction(self._act("Rotate left", lambda: self.rotate(270), "Shift+R"))
        page.addAction(self._act("Rotate 180°", lambda: self.rotate(180)))
        page.addSeparator()
        page.addAction(self._act("Move up", lambda: self.move_by(-1), "["))
        page.addAction(self._act("Move down", lambda: self.move_by(1), "]"))
        page.addAction(self._act("Move to start", lambda: self.doc.move_to(0) or self.refresh()))
        page.addAction(self._act("Move to end", lambda: self.doc.move_to(len(self.doc.pages)) or self.refresh()))
        page.addAction(self._act("Reverse order", self.reverse))
        page.addSeparator()
        page.addAction(self._act("Insert blank page", self.insert_blank, "B"))
        page.addAction(self._act("Insert PDFs or images…", self.open_files))

        convert = bar.addMenu("Convert")
        for label, filt in IMPORTS:
            convert.addAction(self._act(f"{label} to PDF…", lambda _=False, f=filt: self.open_files(f)))
        convert.addSeparator()
        for fmt in ("png", "jpg", "webp", "tiff"):
            convert.addAction(self._act(f"To {fmt.upper()} images", lambda _=False, f=fmt: self.export_images(f)))
        convert.addAction(self._act("To animated GIF", self.export_gif))
        convert.addSeparator()
        convert.addAction(self._act("To text (.txt)", self.export_text))
        convert.addAction(self._act("To Word (.docx), text only", self.export_word))
        convert.addAction(self._act("To Excel (.xlsx)", self.export_excel))
        convert.addAction(self._act("To PowerPoint (.pptx)", self.export_pptx))
        convert.addAction(self._act("Copy all text", self.copy_text))

        tools = bar.addMenu("Tools")
        tools.addAction(self._act("Watermark", lambda: self.focus_tab(1)))
        tools.addAction(self._act("Page numbers", lambda: self.focus_tab(1)))
        tools.addAction(self._act("Page size…", lambda: self.focus_tab(2)))
        tools.addAction(self._act("Compress…", lambda: self.focus_tab(2)))
        tools.addSeparator()
        tools.addAction(self._act("Sign…", lambda: self.focus_tab(1)))
        tools.addAction(self._act("Add barcode…", lambda: self.focus_tab(1)))
        tools.addAction(self._act("Add QR code…", lambda: self.focus_tab(1)))
        tools.addSeparator()
        tools.addAction(self._act("Compare with a PDF…", self.pick_compare))
        tools.addAction(self._act("Protect PDF…", self.protect))
        tools.addAction(self._act("Unlock PDF…", self.unlock))
        tools.addAction(self._act("Repair PDF", self.repair))
        tools.addAction(self._act("Redact text…", self.redact))
        tools.addAction(self._act("Crop pages…", self.crop))
        tools.addAction(self._act("Chat with this PDF…", lambda: self.focus_tab(4)))

        server = bar.addMenu("Server")
        server.addAction(self._act("Word to PDF…", lambda: self.open_files("Word (*.doc *.docx *.rtf *.odt)")))
        server.addAction(self._act("Excel to PDF…", lambda: self.open_files("Excel (*.xls *.xlsx *.ods)")))
        server.addAction(self._act("PowerPoint to PDF…", lambda: self.open_files("PowerPoint (*.ppt *.pptx *.odp)")))
        server.addAction(self._act("E-book to PDF…", lambda: self.open_files("E-books (*.epub *.mobi *.azw3 *.djvu *.pdb)")))
        server.addSeparator()
        server.addAction(self._act("Make searchable (OCR)…", self.run_ocr))
        server.addAction(self._act("Compress on server", lambda: self.export_compressed(True)))
        server.addAction(self._act("Convert to Word", self.export_word))
        server.addAction(self._act("Convert to PDF/A…", self.run_pdfa))

        view = bar.addMenu("View")
        view.addAction(self._act("Zoom in", lambda: self.set_zoom(self.zoom * 1.25), "Ctrl+="))
        view.addAction(self._act("Zoom out", lambda: self.set_zoom(self.zoom / 1.25), "Ctrl+-"))
        view.addAction(self._act("Fit width", self.fit, "Ctrl+0"))
        view.addAction(self._act("Actual size", lambda: self.set_zoom(1)))
        view.addSeparator()
        view.addAction(self._act("Previous page", lambda: self.show_page(-1), "PgUp"))
        view.addAction(self._act("Next page", lambda: self.show_page(1), "PgDown"))
        view.addSeparator()
        self.pages_action = self._act("Pages panel", self.toggle_pages, checkable=True)
        self.pages_action.setChecked(True)
        self.props_action = self._act("Properties panel", self.toggle_props, checkable=True)
        self.props_action.setChecked(True)
        view.addAction(self.pages_action)
        view.addAction(self.props_action)

        help_menu = bar.addMenu("Help")
        help_menu.addAction(self._act("Keyboard shortcuts", self.show_shortcuts, "?"))
        help_menu.addAction(self._act("About raugen-pdf", self.show_about))

    def _tool(self, text: str, slot, checkable: bool = False) -> QToolButton:
        button = QToolButton()
        button.setText(text)
        button.setCheckable(checkable)
        button.clicked.connect(slot)
        return button

    def _build_toolbar(self) -> None:
        bar = QToolBar()
        bar.setMovable(False)
        bar.setIconSize(QSize(16, 16))
        self.addToolBar(bar)
        self.pages_btn = self._tool("Pages", self.toggle_pages, True)
        self.pages_btn.setChecked(True)
        bar.addWidget(self.pages_btn)
        bar.addSeparator()
        bar.addWidget(self._tool("Open", self.open_files))
        self.import_box = QComboBox()
        self.import_box.addItem("Import to PDF")
        for label, _filt in IMPORTS:
            self.import_box.addItem(f"{label} to PDF")
        self.import_box.currentIndexChanged.connect(self._import_chosen)
        bar.addWidget(self.import_box)
        bar.addWidget(self._tool("Blank", self.insert_blank))
        bar.addSeparator()
        bar.addWidget(self._tool("Undo", self.undo))
        bar.addWidget(self._tool("Redo", self.redo))
        bar.addSeparator()
        bar.addWidget(self._tool("Rotate L", lambda: self.rotate(270)))
        bar.addWidget(self._tool("Rotate R", lambda: self.rotate(90)))
        bar.addWidget(self._tool("Delete", self.delete_pages))
        bar.addSeparator()
        bar.addWidget(self._tool("Prev", lambda: self.show_page(-1)))
        bar.addWidget(self._tool("Next", lambda: self.show_page(1)))
        bar.addSeparator()
        bar.addWidget(self._tool("−", lambda: self.set_zoom(self.zoom / 1.25)))
        self.zoom_label = QLabel("100%")
        self.zoom_label.setFixedWidth(44)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bar.addWidget(self.zoom_label)
        bar.addWidget(self._tool("+", lambda: self.set_zoom(self.zoom * 1.25)))
        bar.addWidget(self._tool("Fit", self.fit))
        spacer = QWidget()
        spacer.setSizePolicy(spacer.sizePolicy().horizontalPolicy(), spacer.sizePolicy().verticalPolicy())
        spacer.setMinimumWidth(12)
        bar.addWidget(spacer)
        export = QPushButton("Export PDF")
        export.setObjectName("primary")
        export.clicked.connect(self.export_pdf)
        bar.addWidget(export)
        bar.addSeparator()
        self.props_btn = self._tool("Properties", self.toggle_props, True)
        self.props_btn.setChecked(True)
        bar.addWidget(self.props_btn)

    def _build_body(self) -> None:
        self.splitter = QSplitter()
        self.pages_panel = QWidget()
        self.pages_panel.setFixedWidth(176)
        pages_layout = QVBoxLayout(self.pages_panel)
        pages_layout.setContentsMargins(0, 0, 0, 0)
        pages_layout.setSpacing(0)
        self.pages_header = QLabel("Pages")
        self.pages_header.setStyleSheet(
            "padding:8px 12px; color:#a1a1aa; border-bottom:1px solid #27272a; background:#18181b;"
        )
        self.pages = QListWidget()
        self.pages.setViewMode(QListWidget.ViewMode.IconMode)
        self.pages.setFlow(QListWidget.Flow.TopToBottom)
        self.pages.setWrapping(False)
        self.pages.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.pages.setMovement(QListWidget.Movement.Snap)
        self.pages.setWordWrap(True)
        self.pages.setIconSize(QSize(112, 148))
        self.pages.setGridSize(QSize(164, 188))
        self.pages.setSpacing(4)
        self.pages.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pages.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.pages.itemSelectionChanged.connect(self._pages_selected)
        self.pages.model().rowsMoved.connect(self._pages_reordered)
        pages_layout.addWidget(self.pages_header)
        pages_layout.addWidget(self.pages, 1)
        self.viewer = PageViewer()
        self.viewer.dropped.connect(self.add_paths)
        self.props = self._build_properties()
        self.splitter.addWidget(self.pages_panel)
        self.splitter.addWidget(self.viewer)
        self.splitter.addWidget(self.props)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([176, 860, 324])
        self.setCentralWidget(self.splitter)

    def _section(self, title: str) -> tuple[QWidget, QVBoxLayout]:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(10, 10, 10, 10)
        heading = QLabel(title)
        heading.setStyleSheet("font-weight:700; color:#f4f4f5;")
        layout.addWidget(heading)
        return box, layout

    def _scroll(self, widget: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(widget)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return area

    def _field(self, layout: QVBoxLayout, title: str, widget: QWidget) -> None:
        label = QLabel(title)
        label.setObjectName("muted")
        layout.addWidget(label)
        layout.addWidget(widget)

    def _build_properties(self) -> QTabWidget:
        tabs = QTabWidget()
        tabs.setFixedWidth(324)

        page_box, page_layout = self._section("Page")
        self.page_info = QLabel("No page selected.")
        self.page_info.setObjectName("muted")
        self.page_info.setWordWrap(True)
        page_layout.addWidget(self.page_info)
        nav = QHBoxLayout()
        for text, slot in (("Previous", lambda: self.show_page(-1)), ("Next", lambda: self.show_page(1))):
            button = QPushButton(text)
            button.clicked.connect(slot)
            nav.addWidget(button)
        page_layout.addLayout(nav)
        row = QHBoxLayout()
        for text, slot in (("Rotate L", lambda: self.rotate(270)), ("Rotate R", lambda: self.rotate(90))):
            button = QPushButton(text)
            button.clicked.connect(slot)
            row.addWidget(button)
        page_layout.addLayout(row)
        edit_row = QHBoxLayout()
        for text, slot in (("Copy", self.duplicate), ("Delete", self.delete_pages)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            edit_row.addWidget(button)
        page_layout.addLayout(edit_row)
        export_row = QHBoxLayout()
        for text, slot in (("PDF", lambda: self.export_pdf(True)), ("PNG", lambda: self.export_images("png", True)),
                           ("JPG", lambda: self.export_images("jpg", True))):
            button = QPushButton(text)
            button.clicked.connect(slot)
            export_row.addWidget(button)
        page_layout.addLayout(export_row)
        page_layout.addStretch()
        tabs.addTab(self._scroll(page_box), "Page")

        add_box = QWidget()
        add_layout = QVBoxLayout(add_box)
        add_layout.setContentsMargins(10, 10, 10, 10)
        self.wm_on = QCheckBox("Add a watermark to every page")
        self.wm_on.toggled.connect(self._watermark_changed)
        self.wm_text = QLineEdit("CONFIDENTIAL")
        self.wm_text.textChanged.connect(self._watermark_changed)
        self.wm_size = QSlider(Qt.Orientation.Horizontal)
        self.wm_size.setRange(12, 160)
        self.wm_size.setValue(48)
        self.wm_size.valueChanged.connect(self._watermark_changed)
        self.wm_opacity = QSlider(Qt.Orientation.Horizontal)
        self.wm_opacity.setRange(5, 100)
        self.wm_opacity.setValue(25)
        self.wm_opacity.valueChanged.connect(self._watermark_changed)
        self.wm_diag = QCheckBox("Diagonal")
        self.wm_diag.setChecked(True)
        self.wm_diag.toggled.connect(self._watermark_changed)
        color_btn = QPushButton("Watermark color")
        color_btn.clicked.connect(self._pick_color)
        image_btn = QPushButton("Watermark image…")
        image_btn.clicked.connect(self._pick_watermark_image)
        add_layout.addWidget(QLabel("Watermark"))
        add_layout.addWidget(self.wm_on)
        add_layout.addWidget(self.wm_text)
        self.wm_size_label = QLabel("Size  48")
        self.wm_size_label.setObjectName("muted")
        add_layout.addWidget(self.wm_size_label)
        add_layout.addWidget(self.wm_size)
        self.wm_opacity_label = QLabel("Opacity  25%")
        self.wm_opacity_label.setObjectName("muted")
        add_layout.addWidget(self.wm_opacity_label)
        add_layout.addWidget(self.wm_opacity)
        add_layout.addWidget(self.wm_diag)
        add_layout.addWidget(color_btn)
        add_layout.addWidget(image_btn)
        self.num_on = QCheckBox("Number every page")
        self.num_on.toggled.connect(self._numbers_changed)
        self.num_pos = QComboBox()
        self.num_pos.addItems(["bottom-center", "bottom-right", "bottom-left", "top-center", "top-right", "top-left"])
        self.num_pos.currentTextChanged.connect(self._numbers_changed)
        self.num_fmt = QComboBox()
        self.num_fmt.addItems(["n", "n-of-total", "page-n", "page-n-of-total"])
        self.num_fmt.currentTextChanged.connect(self._numbers_changed)
        self.num_start = QSpinBox()
        self.num_start.setRange(0, 9999)
        self.num_start.setValue(1)
        self.num_start.valueChanged.connect(self._numbers_changed)
        add_layout.addWidget(QLabel("Page numbers"))
        add_layout.addWidget(self.num_on)
        self._field(add_layout, "Position", self.num_pos)
        self._field(add_layout, "Format", self.num_fmt)
        self._field(add_layout, "Start at", self.num_start)
        self.sign_text = QLineEdit()
        self.sign_text.setPlaceholderText("Signature name")
        sign_btn = QPushButton("Add signature")
        sign_btn.clicked.connect(self.add_signature)
        self.qr_text = QLineEdit()
        self.qr_text.setPlaceholderText("QR code text")
        qr_btn = QPushButton("Add QR code")
        qr_btn.clicked.connect(self.add_qr)
        self.bar_text = QLineEdit()
        self.bar_text.setPlaceholderText("Barcode value")
        bar_btn = QPushButton("Add barcode")
        bar_btn.clicked.connect(self.add_barcode)
        add_layout.addWidget(QLabel("Marks"))
        add_layout.addWidget(self.sign_text)
        add_layout.addWidget(sign_btn)
        add_layout.addWidget(self.qr_text)
        add_layout.addWidget(qr_btn)
        add_layout.addWidget(self.bar_text)
        add_layout.addWidget(bar_btn)
        add_layout.addStretch()
        tabs.addTab(self._scroll(add_box), "Add")

        doc_box = QWidget()
        doc_layout = QVBoxLayout(doc_box)
        doc_layout.setContentsMargins(10, 10, 10, 10)
        self.size_box = QComboBox()
        self.size_box.addItems(["original", "a4", "a3", "a5", "letter", "legal"])
        self.size_box.currentTextChanged.connect(self._layout_changed)
        self.orient_box = QComboBox()
        self.orient_box.addItems(["auto", "portrait", "landscape"])
        self.orient_box.currentTextChanged.connect(self._layout_changed)
        self.fit_box = QComboBox()
        self.fit_box.addItems(["fit", "fill", "actual"])
        self.fit_box.currentTextChanged.connect(self._layout_changed)
        self.margin_box = QSpinBox()
        self.margin_box.setRange(0, 72)
        self.margin_box.valueChanged.connect(self._layout_changed)
        self.compress_box = QComboBox()
        self.compress_box.addItems(["screen", "ebook", "printer", "prepress", "default"])
        self.compress_box.setCurrentText("ebook")
        self.compress_box.currentTextChanged.connect(lambda value: setattr(self.doc, "compression", value))
        compress_btn = QPushButton("Compress PDF")
        compress_btn.clicked.connect(self.export_compressed)
        compare_btn = QPushButton("Compare with a PDF…")
        compare_btn.clicked.connect(self.pick_compare)
        self.highlight_box = QCheckBox("Highlight differences")
        self.highlight_box.setChecked(True)
        self.highlight_box.toggled.connect(self._set_highlight)
        self._field(doc_layout, "Page size", self.size_box)
        self._field(doc_layout, "Orientation", self.orient_box)
        self._field(doc_layout, "Fit", self.fit_box)
        self._field(doc_layout, "Margin", self.margin_box)
        self._field(doc_layout, "Compress", self.compress_box)
        doc_layout.addWidget(compress_btn)
        doc_layout.addWidget(QLabel("Compare"))
        doc_layout.addWidget(compare_btn)
        doc_layout.addWidget(self.highlight_box)
        doc_layout.addStretch()
        tabs.addTab(self._scroll(doc_box), "Document")

        export_box = QWidget()
        export_layout = QVBoxLayout(export_box)
        export_layout.setContentsMargins(10, 10, 10, 10)
        self.scale_box = QComboBox()
        self.scale_box.addItems(["1", "2", "3", "4"])
        self.scale_box.setCurrentText("2")
        self.scale_box.currentTextChanged.connect(lambda value: setattr(self.doc, "image_scale", int(value)))
        self._field(export_layout, "Image size", self.scale_box)
        export_layout.addWidget(QLabel("Images"))
        image_row = QHBoxLayout()
        for text, slot in (("PNG", lambda: self.export_images("png")), ("JPG", lambda: self.export_images("jpg")),
                           ("GIF", self.export_gif)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            image_row.addWidget(button)
        export_layout.addLayout(image_row)
        export_layout.addWidget(QLabel("Document"))
        for text, slot in (("Split pages", self.split_pages), ("Text", self.export_text), ("Word", self.export_word),
                           ("Excel", self.export_excel), ("PowerPoint", self.export_pptx)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            export_layout.addWidget(button)
        export_layout.addStretch()
        tabs.addTab(self._scroll(export_box), "Export")

        chat_box = QWidget()
        chat_layout = QVBoxLayout(chat_box)
        self.chat_search = QLineEdit()
        self.chat_search.setPlaceholderText("Search this PDF")
        self.chat_search.returnPressed.connect(self.search_text)
        search_btn = QPushButton("Search")
        search_btn.clicked.connect(self.search_text)
        self.chat_view = QTextEdit()
        self.chat_view.setReadOnly(True)
        chat_layout.addWidget(self.chat_search)
        chat_layout.addWidget(search_btn)
        chat_layout.addWidget(self.chat_view)
        tabs.addTab(chat_box, "Chat")
        self.tabs = tabs
        return tabs

    def _build_status(self) -> None:
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("Open a file or choose a tool from the Convert menu.")

    def notice(self, text: str) -> None:
        self.status.showMessage(text, 6000)

    def error(self, text: str) -> None:
        self.status.showMessage(text, 8000)
        QMessageBox.warning(self, "raugen-pdf", text)

    def refresh(self) -> None:
        count = len(self.doc.pages)
        self.pages_header.setText(f"Pages · {count}" if count else "Pages")
        self.pages.blockSignals(True)
        self.pages.clear()
        for index, page in enumerate(self.doc.pages):
            source = self.doc.sources.get(page.source) if page.source else None
            name = source.name if source else "Blank"
            item = QListWidgetItem(str(index + 1))
            item.setToolTip(name)
            item.setData(Qt.ItemDataRole.UserRole, page.id)
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            try:
                thumb = engine.preview_page(self.doc, page, scale=0.28)
                item.setIcon(icon_from_image(thumb))
            except Exception:
                pass
            self.pages.addItem(item)
            if page.id in self.doc.selected or page.id == self.doc.current:
                item.setSelected(True)
        self.pages.blockSignals(False)
        self._refresh_viewer()
        self._refresh_page_info()
        self.zoom_label.setText(f"{int(self.zoom * 100)}%")
        if self.doc.pages:
            position = next((i + 1 for i, page in enumerate(self.doc.pages) if page.id == self.doc.current), 0)
            files = len({page.source for page in self.doc.pages if page.source})
            self.status.showMessage(
                f"Page {position or '–'} of {len(self.doc.pages)}    {len(self.doc.selected)} selected    {files} file{'s' if files != 1 else ''}"
            )
        else:
            self.status.showMessage("Open a file or choose a tool from the Convert menu.")

    def _refresh_viewer(self) -> None:
        page = self.doc.page_by_id(self.doc.current)
        if not page:
            self.viewer.show_image(None, "Drop PDFs, images, or Office files here\nor click Open. Several files merge into one document.")
            return
        scale = self.zoom * 1.4
        if self.fit_width:
            scale = max(0.4, (self.viewer.viewport().width() - 80) / max(page.width, 1))
            self.zoom = scale / 1.4
        image = engine.preview_page(self.doc, page, scale=max(0.4, scale))
        if self.compare_path:
            other = StudioDocument()
            try:
                engine.add_path(other, self.compare_path)
                index = self.doc.pages.index(page)
                if index < len(other.pages):
                    right = engine.preview_page(other, other.pages[index], scale=max(0.4, scale))
                    if self.highlight:
                        image = engine.difference_image(image, right)
                    else:
                        canvas = image.convert("RGB")
                        pair = canvas.copy()
                        from PIL import Image
                        pair = Image.new("RGB", (image.width + right.width + 16, max(image.height, right.height)), "#09090b")
                        pair.paste(image, (0, 0))
                        pair.paste(right, (image.width + 16, 0))
                        image = pair
            except Exception as exc:
                self.notice(str(exc))
        self.viewer.show_image(pixmap_from_image(image), "")
        self.viewer.verticalScrollBar().setValue(0)
        self.zoom_label.setText(f"{int(self.zoom * 100)}%")

    def _refresh_page_info(self) -> None:
        page = self.doc.page_by_id(self.doc.current)
        if not page:
            self.page_info.setText("No page selected.")
            return
        source = self.doc.sources.get(page.source) if page.source else None
        width, height = self.doc.display_size(page)
        origin = f"{source.name} · p{page.index + 1}" if source and source.kind == "pdf" else (source.name if source else "Blank page")
        self.page_info.setText(
            f"Position  {self.doc.pages.index(page) + 1} of {len(self.doc.pages)}\n"
            f"From  {origin}\n"
            f"Size  {round(width / engine.POINTS_PER_MM)} × {round(height / engine.POINTS_PER_MM)} mm\n"
            f"Rotation  {page.rotation}°"
        )

    def _pages_selected(self) -> None:
        ids = [item.data(Qt.ItemDataRole.UserRole) for item in self.pages.selectedItems()]
        if not ids:
            return
        self.doc.selected = ids
        self.doc.current = ids[-1]
        self._refresh_viewer()
        self._refresh_page_info()

    def _pages_reordered(self) -> None:
        ids = [self.pages.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.pages.count())]
        by_id = {page.id: page for page in self.doc.pages}
        if ids and all(page_id in by_id for page_id in ids):
            self.doc.push()
            self.doc.pages = [by_id[page_id] for page_id in ids]
            self.refresh()

    def _import_chosen(self, index: int) -> None:
        if index <= 0:
            return
        _label, filt = IMPORTS[index - 1]
        self.import_box.setCurrentIndex(0)
        self.open_files(filt)

    def open_files(self, filt: str | None = None) -> None:
        filt = filt or "raugen-pdf files (*.pdf *.png *.jpg *.jpeg *.webp *.gif *.bmp *.tif *.tiff *.txt *.csv *.html *.htm *.doc *.docx *.rtf *.odt *.xls *.xlsx *.ods *.ppt *.pptx *.odp *.epub *.mobi *.azw3 *.djvu *.pdb)"
        paths, _ = QFileDialog.getOpenFileNames(self, "Open", "", filt)
        if paths:
            self.add_paths(paths)

    def add_paths(self, paths: list[str]) -> None:
        at = None
        if self.doc.current:
            at = next((i + 1 for i, page in enumerate(self.doc.pages) if page.id == self.doc.current), None)
        for path in paths:
            password = None
            while True:
                try:
                    engine.add_path(self.doc, path, password, at)
                    break
                except NeedPassword:
                    password, ok = QInputDialog.getText(self, "Password", f"{Path(path).name} is locked.", QLineEdit.EchoMode.Password)
                    if not ok:
                        break
                except Exception as exc:
                    self.error(str(exc))
                    break
        self.refresh()

    def export_pdf(self, selected_only: bool = False) -> None:
        if not self.doc.pages:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export PDF", f"{self.doc.file_name}.pdf", "PDF (*.pdf)")
        if path:
            self._run(lambda: engine.export_pdf(self.doc, path, selected_only) or f"Saved {path}")

    def export_compressed(self, keep_text: bool = False) -> None:
        if not self.doc.pages:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Compress PDF", f"{self.doc.file_name}-compressed.pdf", "PDF (*.pdf)")
        if path:
            self._run(lambda: engine.compress_pdf(self.doc, path, keep_text) or f"Saved {path}")

    def split_pages(self) -> None:
        if not self.doc.pages:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Split pages", f"{self.doc.file_name}-pages.zip", "Zip (*.zip)")
        if path:
            self._run(lambda: engine.split_pages(self.doc, path) or f"Saved {path}")

    def export_images(self, fmt: str, selected_only: bool = False) -> None:
        if not self.doc.pages:
            return
        folder = QFileDialog.getExistingDirectory(self, "Export images")
        if folder:
            self._run(lambda: engine.export_images(self.doc, folder, fmt, selected_only) and f"Saved images to {folder}")

    def export_gif(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export GIF", f"{self.doc.file_name}.gif", "GIF (*.gif)")
        if path:
            self._run(lambda: engine.export_gif(self.doc, path) or f"Saved {path}")

    def export_text(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export text", f"{self.doc.file_name}.txt", "Text (*.txt)")
        if path:
            self._run(lambda: engine.export_text(self.doc, path) or f"Saved {path}")

    def export_word(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Word", f"{self.doc.file_name}.docx", "Word (*.docx)")
        if path:
            self._run(lambda: engine.export_word(self.doc, path) or f"Saved {path}")

    def export_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Excel", f"{self.doc.file_name}.xlsx", "Excel (*.xlsx)")
        if path:
            self._run(lambda: engine.pdf_to_excel(self.doc, path) or f"Saved {path}")

    def export_pptx(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export PowerPoint", f"{self.doc.file_name}.pptx", "PowerPoint (*.pptx)")
        if path:
            self._run(lambda: engine.pdf_to_pptx(self.doc, path) or f"Saved {path}")

    def copy_text(self) -> None:
        QApplication.clipboard().setText(engine.extract_text(self.doc))
        self.notice("Copied document text.")

    def close_document(self) -> None:
        if self.doc.pages and QMessageBox.question(self, "Close", "Close this document?") != QMessageBox.StandardButton.Yes:
            return
        self.doc.clear()
        self.compare_path = None
        self.refresh()

    def undo(self) -> None:
        self.doc.undo()
        self.refresh()

    def redo(self) -> None:
        self.doc.redo()
        self.refresh()

    def select_all(self) -> None:
        self.doc.select_all()
        self.refresh()

    def deselect(self) -> None:
        self.doc.selected = []
        self.refresh()

    def duplicate(self) -> None:
        self.doc.duplicate()
        self.refresh()

    def delete_pages(self) -> None:
        self.doc.remove()
        self.refresh()

    def rotate(self, degrees: int) -> None:
        self.doc.rotate(degrees)
        self.refresh()

    def move_by(self, delta: int) -> None:
        self.doc.move_by(delta)
        self.refresh()

    def reverse(self) -> None:
        self.doc.reverse()
        self.refresh()

    def insert_blank(self) -> None:
        self.doc.insert_blank()
        self.refresh()

    def show_page(self, delta: int) -> None:
        if not self.doc.pages:
            return
        index = next((i for i, page in enumerate(self.doc.pages) if page.id == self.doc.current), 0)
        index = max(0, min(len(self.doc.pages) - 1, index + delta))
        page = self.doc.pages[index]
        self.doc.current = page.id
        self.doc.selected = [page.id]
        self.refresh()

    def set_zoom(self, value: float) -> None:
        self.fit_width = False
        self.zoom = max(0.25, min(4.0, value))
        self.refresh()

    def fit(self) -> None:
        self.fit_width = True
        self.refresh()

    def toggle_pages(self) -> None:
        visible = not self.pages_panel.isVisible()
        self.pages_panel.setVisible(visible)
        self.pages_btn.setChecked(visible)
        self.pages_action.setChecked(visible)

    def toggle_props(self) -> None:
        visible = not self.props.isVisible()
        self.props.setVisible(visible)
        self.props_btn.setChecked(visible)
        self.props_action.setChecked(visible)

    def focus_tab(self, index: int) -> None:
        self.props.setVisible(True)
        self.tabs.setCurrentIndex(index)

    def show_shortcuts(self) -> None:
        QMessageBox.information(
            self,
            "Keyboard shortcuts",
            "Ctrl+O  Open\nCtrl+S  Export PDF\nCtrl+Z  Undo\nCtrl+Shift+Z  Redo\n"
            "Ctrl+A  Select all\nCtrl+D  Duplicate\nDel  Delete\nR  Rotate right\n"
            "Shift+R  Rotate left\n[ / ]  Move pages\nB  Blank page\n"
            "Page Up / Page Down  Previous or next page\nCtrl+0  Fit width",
        )

    def show_about(self) -> None:
        QMessageBox.information(
            self,
            "About raugen-pdf",
            "raugen-pdf is a desktop PDF editor.\nOpen, arrange, mark, and export PDF pages.",
        )

    def _watermark_changed(self) -> None:
        self.doc.watermark.enabled = self.wm_on.isChecked()
        self.doc.watermark.text = self.wm_text.text()
        self.doc.watermark.size = self.wm_size.value()
        self.doc.watermark.opacity = self.wm_opacity.value() / 100
        self.wm_size_label.setText(f"Size  {self.wm_size.value()}")
        self.wm_opacity_label.setText(f"Opacity  {self.wm_opacity.value()}%")
        self.doc.watermark.diagonal = self.wm_diag.isChecked()
        self._refresh_viewer()

    def _numbers_changed(self) -> None:
        self.doc.numbers.enabled = self.num_on.isChecked()
        self.doc.numbers.position = self.num_pos.currentText()
        self.doc.numbers.format = self.num_fmt.currentText()
        self.doc.numbers.start = self.num_start.value()
        self._refresh_viewer()

    def _layout_changed(self) -> None:
        self.doc.layout.size = self.size_box.currentText()
        self.doc.layout.orientation = self.orient_box.currentText()
        self.doc.layout.fit = self.fit_box.currentText()
        self.doc.layout.margin = self.margin_box.value()

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(QColor(self.doc.watermark.color), self)
        if color.isValid():
            self.doc.watermark.color = color.name()
            self._refresh_viewer()

    def _pick_watermark_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Watermark image", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if path:
            self.doc.watermark.kind = "image"
            self.doc.watermark.image_path = path
            self.doc.watermark.enabled = True
            self.wm_on.setChecked(True)
            self._refresh_viewer()

    def _place_mark(self, kind: str, png: bytes) -> None:
        pages = [page.id for page in self.doc.targets()] or ([self.doc.current] if self.doc.current else [])
        if not pages:
            self.error("Select a page first.")
            return
        self.doc.push()
        self.doc.marks.append(Mark(new_id(), kind, pages, png=png))
        self.refresh()

    def add_signature(self) -> None:
        self._place_mark("signature", engine.make_signature(self.sign_text.text() or "Signed"))

    def add_qr(self) -> None:
        self._place_mark("qr", engine.make_qr(self.qr_text.text() or "https://raugen.com"))

    def add_barcode(self) -> None:
        try:
            self._place_mark("barcode", engine.make_barcode(self.bar_text.text() or "RAUGEN"))
        except Exception as exc:
            self.error(str(exc))

    def pick_compare(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Compare with", "", "PDF (*.pdf)")
        if path:
            self.compare_path = path
            self.focus_tab(2)
            self.refresh()

    def _set_highlight(self, value: bool) -> None:
        self.highlight = value
        self._refresh_viewer()

    def protect(self) -> None:
        password, ok = QInputDialog.getText(self, "Protect PDF", "Password", QLineEdit.EchoMode.Password)
        if not ok or not password:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save protected PDF", f"{self.doc.file_name}-locked.pdf", "PDF (*.pdf)")
        if path:
            self._run(lambda: engine.protect_pdf(self.doc, path, password) or f"Saved {path}")

    def unlock(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Unlock PDF", "", "PDF (*.pdf)")
        if not path:
            return
        password, ok = QInputDialog.getText(self, "Unlock PDF", "Password", QLineEdit.EchoMode.Password)
        if not ok:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Save unlocked PDF", Path(path).stem + "-unlocked.pdf", "PDF (*.pdf)")
        if out:
            self._run(lambda: engine.unlock_pdf(path, password, out) or f"Saved {out}")

    def repair(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Repair PDF", f"{self.doc.file_name}-repaired.pdf", "PDF (*.pdf)")
        if path:
            self._run(lambda: engine.repair_pdf(self.doc, path) or f"Saved {path}")

    def redact(self) -> None:
        query, ok = QInputDialog.getText(self, "Redact", "Text to cover")
        if ok and query:
            def work():
                hits = engine.redact_text(self.doc, query)
                return f"Redacted {hits} match{'es' if hits != 1 else ''}."
            self._run(work, refresh=True)

    def crop(self) -> None:
        margin, ok = QInputDialog.getInt(self, "Crop", "Margin in points", 18, 0, 200)
        if ok:
            engine.crop_pages(self.doc, margin)
            self.refresh()

    def run_ocr(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "OCR PDF", f"{self.doc.file_name}-ocr.pdf", "PDF (*.pdf)")
        if path:
            self._run(lambda: engine.run_ocr(self.doc, path) or f"Saved {path}")

    def run_pdfa(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "PDF/A", f"{self.doc.file_name}-pdfa.pdf", "PDF (*.pdf)")
        if path:
            self._run(lambda: engine.run_pdfa(self.doc, path) or f"Saved {path}")

    def search_text(self) -> None:
        query = self.chat_search.text().strip().lower()
        text = engine.extract_text(self.doc)
        if not query:
            self.chat_view.setPlainText(text)
            return
        hits = [line for line in text.splitlines() if query in line.lower()]
        if hits:
            self.chat_view.setPlainText(f"{len(hits)} match{'es' if len(hits) != 1 else ''}\n\n" + "\n".join(hits))
        else:
            self.chat_view.setPlainText("No matches in the extracted text.")

    def _run(self, fn, refresh: bool = False) -> None:
        self.status.showMessage("Working…")
        self.job = JobThread(fn, self)
        self.job.done.connect(lambda text: (self.notice(text), self.refresh() if refresh else None))
        self.job.failed.connect(self.error)
        self.job.start()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.add_paths(paths)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("raugen-pdf")
    app.setApplicationDisplayName("raugen-pdf")
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    window.show()
    return app.exec()
