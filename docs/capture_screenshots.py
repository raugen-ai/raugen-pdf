"""Capture Linux screenshots of the running PDF Editing Studio."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from raugen_pdf import engine
from raugen_pdf.studio import STYLE, StudioWindow

ROOT = Path(__file__).resolve().parent
UI = ROOT / "ui"


def write_sample(path: Path) -> None:
    pdf = canvas.Canvas(str(path), pagesize=A4)
    pages = [
        ("RauGen PDF Studio", "Open, arrange, and export PDF pages."),
        ("Page tools", "Rotate, duplicate, watermark, and number pages."),
        ("Export", "Write PDF, images, Word, Excel, or PowerPoint."),
    ]
    for title, body in pages:
        pdf.setFillColorRGB(0.97, 0.97, 0.98)
        pdf.rect(0, 0, 595, 842, fill=1, stroke=0)
        pdf.setFillColorRGB(0.09, 0.09, 0.11)
        pdf.setFont("Times-Bold", 28)
        pdf.drawString(72, 720, title)
        pdf.setFont("Times-Roman", 14)
        pdf.drawString(72, 690, body)
        pdf.setStrokeColorRGB(0.39, 0.40, 0.95)
        pdf.setLineWidth(3)
        pdf.line(72, 670, 240, 670)
        pdf.setFillColorRGB(0.25, 0.25, 0.28)
        y = 630
        for line in (
            "This sample document is used for the desktop studio screenshots.",
            "The pages panel lists every page. The viewer shows the current page.",
            "Properties on the right cover page edits, marks, layout, and export.",
        ):
            pdf.drawString(72, y, line)
            y -= 22
        pdf.showPage()
    pdf.save()


def grab(window: StudioWindow, app: QApplication, name: str) -> None:
    app.processEvents()
    window.viewer.verticalScrollBar().setValue(0)
    app.processEvents()
    path = UI / name
    window.grab().save(str(path))
    print(path)


def main() -> None:
    UI.mkdir(parents=True, exist_ok=True)
    sample = UI / "studio-sample.pdf"
    write_sample(sample)
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    window.resize(1280, 820)
    window.show()
    engine.add_path(window.doc, str(sample))
    window.refresh()
    window.pages.item(0).setSelected(True)
    grab(window, app, "studio.png")
    window.tabs.setCurrentIndex(1)
    window.wm_on.setChecked(True)
    window.num_on.setChecked(True)
    grab(window, app, "add.png")
    window.tabs.setCurrentIndex(2)
    grab(window, app, "document.png")
    window.tabs.setCurrentIndex(3)
    grab(window, app, "export.png")
    window.tabs.setCurrentIndex(4)
    window.chat_search.setText("studio")
    window.search_text()
    grab(window, app, "chat.png")
    window.close()


if __name__ == "__main__":
    main()
