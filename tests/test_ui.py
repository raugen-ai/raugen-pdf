import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

from raugen_pdf.studio import STYLE, StudioWindow


def test_studio_window_layout() -> None:
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    assert window.windowTitle() == "raugen-pdf"
    menus = [action.text() for action in window.menuBar().actions()]
    assert menus == ["File", "Edit", "Page", "Convert", "Tools", "Server", "View", "Help"]
    brand = window.menuBar().cornerWidget(Qt.Corner.TopLeftCorner)
    assert brand is window.brand
    brand_label = next(label for label in brand.findChildren(QLabel) if label.text() == "raugen-pdf")
    assert brand.width() >= brand_label.sizeHint().width()
    assert window.pages_panel.width() == 176
    assert window.pages_header.text() == "Pages"
    assert window.tabs.count() == 5
    assert [window.tabs.tabText(i) for i in range(5)] == ["Page", "Add", "Document", "Export", "Chat"]
    window.close()


def test_selected_page_thumbnail_stays_readable(tmp_path) -> None:
    from reportlab.pdfgen import canvas

    from raugen_pdf import engine

    source = tmp_path / "page.pdf"
    pdf = canvas.Canvas(str(source))
    pdf.setFillColorRGB(0.95, 0.95, 0.97)
    pdf.rect(0, 0, 595, 842, fill=1, stroke=0)
    pdf.drawString(72, 720, "Thumb")
    pdf.save()

    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    window.resize(1280, 820)
    window.show()
    engine.add_path(window.doc, str(source))
    window.refresh()
    app.processEvents()
    item = window.pages.item(0)
    item.setSelected(True)
    app.processEvents()
    viewer = window.viewer.label.pixmap()
    assert viewer is not None and viewer.height() > 200
    assert window.viewer.verticalScrollBar().value() == 0
    grab = window.pages.grab().toImage()
    rect = window.pages.visualItemRect(item)
    sample = grab.pixelColor(rect.x() + 24, rect.y() + 40)
    assert sample.lightness() > 180
    window.close()


def test_previous_and_next_page(tmp_path) -> None:
    from reportlab.pdfgen import canvas

    from raugen_pdf import engine

    source = tmp_path / "pages.pdf"
    pdf = canvas.Canvas(str(source))
    pdf.drawString(72, 720, "One")
    pdf.showPage()
    pdf.drawString(72, 720, "Two")
    pdf.save()

    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    engine.add_path(window.doc, str(source))
    window.refresh()
    first = window.doc.current
    window.show_page(1)
    assert window.doc.current != first
    window.show_page(-1)
    assert window.doc.current == first
    window.close()
