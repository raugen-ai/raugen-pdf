# raugen-pdf user guide

This guide describes the raugen-pdf workspace and the tasks you can complete in the editor.

![raugen-pdf with page thumbnails and the current page in the viewer](ui/studio.png)

## Workspace

Start the studio from the repository root. On Windows, double-click `run.bat` or run `py -3 run.py`. On macOS, double-click `run.command` or run `python3 run.py`. On Linux, run `make run` or `python3 run.py`. It opens at [http://127.0.0.1:8771/](http://127.0.0.1:8771/).

The workspace has five areas:

| Area | Purpose |
| --- | --- |
| Toolbar | Open, insert, blank page, undo, redo, rotate, delete, previous or next page, zoom, and Export PDF |
| Pages | Thumbnails for every page in the open document |
| Viewer | The current page, or a comparison of two PDFs |
| Inspector | Page, Add, Document, Export, and Chat tabs |

The studio opens in dark mode. Use **Light** or **Dark** in the header to switch, and the choice stays on this device.

The status bar shows the current page, the number of selected pages, and the number of source files.

## Open a document

1. Click **Open** on the toolbar, or drop files on the viewer.
2. Select one or more files. Opening several files merges their pages into one document.
3. If a PDF is password-protected, enter the password when asked.

You can also import a specific format from **Convert** or from the toolbar **Import to PDF** list:

- JPEG, PNG, TXT, CSV

Text and CSV files convert to PDF in the editor.

**File → Close document** clears the open pages.

## Arrange pages

Select a thumbnail to inspect that page. Hold Ctrl or Shift to select more than one page. Drag thumbnails to change order.

| Task | Where |
| --- | --- |
| Select all pages | **Edit → Select all pages** |
| Clear the selection | **Edit → Deselect** |
| Duplicate pages | **Edit → Duplicate pages**, or **Copy** on the Page tab |
| Delete pages | **Edit → Delete pages**, toolbar **Delete**, or **Delete** on the Page tab |
| Rotate right, left, or 180° | **Page** menu, toolbar, or Page tab |
| Move up or down | **Page → Move up** / **Move down**, or drag a thumbnail |
| Move to start or end | **Page → Move to start** / **Move to end** |
| Reverse order | **Page → Reverse order** |
| Insert a blank page | **Page → Insert blank page**, toolbar **Blank**, or **B** |
| Insert more files | **Page → Insert PDFs or images…** |

**Edit → Undo** and **Edit → Redo** reverse page and mark changes.

The **Page** tab shows the source file, page size, and rotation. From that tab you can move to the previous or next page, rotate, copy, delete, or export the selected page as PDF, PNG, or JPG. Use toolbar **Prev** and **Next**, or Page Up and Page Down, to change pages.

## Add watermarks, numbers, and marks

Open the **Add** tab, or choose **Tools → Watermark**, **Page numbers**, **Sign…**, **Add barcode…**, or **Add QR code…**.

![Add tab with a CONFIDENTIAL watermark and page numbers enabled](ui/add.png)

### Watermark

1. Enable **Add a watermark to every page**.
2. Enter the watermark text, or choose **Watermark image…**.
3. Set size, opacity, color, and diagonal placement.

The watermark appears in the viewer and is written into exported pages.

### Page numbers

1. Enable **Number every page**.
2. Choose the position and format.
3. Set the starting number.

Formats are the number alone, `n / total`, `Page n`, and `Page n of total`.

### Signature, QR code, and barcode

1. Select the page that should receive the mark.
2. Enter the signature name, QR text, or barcode value.
3. Click **Add signature**, **Add QR code**, or **Add barcode**.

The mark is placed on the selected page. Export PDF to keep it in the file.

## Page size, compression, and compare

Open the **Document** tab, or choose **Tools → Page size…**, **Compress…**, or **Compare with a PDF…**.

![Document tab with page size, compression, and compare controls](ui/document.png)

### Page size

Choose original, A4, A3, A5, Letter, or Legal. Then set **Orientation**, **Fit**, and **Margin**. These settings apply when you export PDF.

### Compression

Choose a compression preset, then click **Compress PDF**. The presets are screen, ebook, printer, prepress, and default.

**File → Export compressed PDF** writes the same compressed file. Compression renders each page as an image. **Server → Compress** writes the same compressed file.

### Compare

1. Click **Compare with a PDF…** and choose the second file.
2. Leave **Highlight differences** on to mark changed areas in the viewer.
3. Turn highlighting off to see the two pages side by side.

## Export and convert

**Export PDF** on the toolbar, or **File → Export PDF**, writes the current document. **File → Export selected pages…** writes only the selected pages.

![Export tab with image, split, text, Word, Excel, and PowerPoint actions](ui/export.png)

| Output | Where |
| --- | --- |
| PDF | **File → Export PDF** or the toolbar |
| Selected pages as PDF | **File → Export selected pages…** |
| One PDF per page, in a zip file | **File → Split into single pages** or Export **Split** |
| Compressed PDF | **File → Export compressed PDF** |
| PNG, JPG, WEBP, TIFF | **Convert → To PNG/JPG/WEBP/TIFF images** |
| Animated GIF | **Convert → To animated GIF** |
| Text | **Convert → To text (.txt)** |
| Word | **Convert → To Word (.docx), text only** |
| Excel | **Convert → To Excel (.xlsx)** |
| PowerPoint | **Convert → To PowerPoint (.pptx)** |
| Clipboard | **Convert → Copy all text** |

The **Export** tab also writes PNG, JPG, GIF, split pages, text, Word, Excel, and PowerPoint. **Image size** on that tab sets the scale used for image export.

Word export writes the extracted text of each page. Excel writes detected tables, or the page text when no table is found. PowerPoint writes each page as a slide image.

## Tools

| Tool | What it does |
| --- | --- |
| Protect PDF… | Asks for a password and writes an encrypted PDF |
| Unlock PDF… | Opens a locked PDF with its password and writes an unlocked copy |
| Repair PDF | Writes a new PDF from the open document |
| Redact text… | Covers matching text on the page |
| Crop pages… | Asks for a margin in points and updates the page size |
| Chat with this PDF… | Opens the Chat tab |

## Search

Open the **Chat** tab. Enter a word or phrase. The tab lists matching lines from the extracted text. An empty search shows the full extracted text.

![Chat tab showing lines that match the search term pages](ui/chat.png)

## View

| Action | Where |
| --- | --- |
| Zoom in or out | Toolbar **+** / **−** |

## Keyboard shortcuts

**Help → Keyboard shortcuts** lists the same keys.

| Shortcut | Action |
| --- | --- |
| Ctrl+O | Open |
| Ctrl+S | Export PDF |
| Ctrl+Z | Undo |
| Ctrl+Shift+Z | Redo |
| Ctrl+A | Select all pages |
| Esc | Deselect |
| Ctrl+D | Duplicate pages |
| Del | Delete pages |
| R | Rotate right |
| Shift+R | Rotate left |
| [ | Move pages up |
| ] | Move pages down |
| B | Insert blank page |
| Ctrl+= | Zoom in |
| Ctrl+- | Zoom out |
| Ctrl+0 | Fit width |
| Page Up | Previous page |
| Page Down | Next page |
| ? | Keyboard shortcuts |

## Related documents

- [Product overview](../README.md)
- [Screenshots](ui/README.md)
- [Packaging](../packaging/README.md)
- [Python library](LIBRARY.md)
