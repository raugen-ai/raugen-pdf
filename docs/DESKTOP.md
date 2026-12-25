# Using the RauGen PDF Editing Studio

The desktop studio uses Qt Widgets. The layout matches the RauGen web studio: menus, toolbar, pages, viewer, and a properties column.

The screenshots below show the Linux application with [`ui/studio-sample.pdf`](ui/studio-sample.pdf). They are full window captures, not mockups. Widget appearance may differ on macOS and Windows. See [screenshot inputs](ui/README.md).

## Open and arrange pages

Open files from **File**, the toolbar, or by dropping them on the viewer. Each page appears in the left **Pages** panel. Select a thumbnail to inspect that page. Drag thumbnails to reorder them.

The **Page** tab shows the source file, size, and rotation. Rotate, copy, delete, or export the selected page from that tab.

![Studio window with page thumbnails and the current page in the viewer](ui/studio.png)

## Add marks

The **Add** tab watermarks every page, numbers pages, and places a signature, QR code, or barcode on the current page.

![Add tab with a CONFIDENTIAL watermark and page numbers enabled](ui/add.png)

## Document layout and compare

The **Document** tab sets page size, orientation, fit, margin, and compression. **Compare with a PDF…** opens a second file and can highlight differences in the viewer.

![Document tab with page size, compression, and compare controls](ui/document.png)

## Export

**Export PDF** writes the current document. The **Export** tab writes PNG, JPG, GIF, split pages, text, Word, Excel, or PowerPoint.

![Export tab with image and Office conversion actions](ui/export.png)

## Search extracted text

The **Chat** tab searches the extracted text of the open document. It lists matching lines; it does not call a remote model.

![Chat tab showing lines that match the search term studio](ui/chat.png)
