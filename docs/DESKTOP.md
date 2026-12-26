# Using Raugen PDF

[Install and launch](../README.md#run-locally) · [Screenshot gallery](ui/README.md) · [Python API](LIBRARY.md)

## Send only the cover and closing page

1. Choose **Open** and load a document with at least three pages.
2. In **Pages**, click the first thumbnail. Hold **Ctrl** on Windows or Linux, or **⌘** on macOS, and click the last thumbnail.
3. Check the bottom status bar for **2 selected**. If needed, use **Organize → Rotate right** to turn both pages.
4. Choose **Convert & export → Selected PDF** in the right panel. Open the download and confirm it contains two pages. The full document stays open.

![The first page of the brief fitted between page thumbnails and page properties](ui/studio.png)

## Navigate the workspace

Use **File** for opening and exporting work, **Edit** for changes and **View** for panel visibility and full screen. **Help** opens the studio information. Press **Escape** to dismiss an open menu.

The tabs above the toolbar group commands by task. Use **View → Hide side panels** for more space and **View → Show side panels** to restore them. The studio starts in dark mode. The theme button in the header switches between light and dark and remembers your choice when browser storage is available.

The left panel holds page thumbnails. The canvas shows the current page. In **Organize**, the right panel shows the page dimensions and rotation. The status bar counts pages, selected pages and source files. Use **Fit page** below the canvas to return to automatic sizing after zooming.

## Assemble and reorder a document

**Open** starts a document. Choose multiple files together to combine them. To keep the current work and append material, use **Insert file**. Click a single thumbnail before editing one page, since an import can select several pages. Shift-click to extend a range. Use **Edit → Select all pages** for the entire document.

Under **Organize**, use **Move up** and **Move down** in the inspector to change the order. **Duplicate** creates a copy. **Blank page** inserts a separator. Check the thumbnails before using **Reverse** or **Delete** and use **Undo** to correct a mistake.

## Add review marks

Under **Insert**, enter watermark text and check **Enabled**. Page numbers have their own switch. The signature control creates a visible stamp from typed text. It does not authenticate the document. For a QR code or barcode, enter the value and use the corresponding add button. Verify readability in the exported PDF.

## Review and protect a copy

- In **Find**, choose **Load document text**, then enter a phrase. Reload the text after changing the document.
- In **Document**, choose **Compare** and open another PDF. Navigate by page number to review both copies. Choose **Exit comparison** to return.
- Check page size and crop margins before applying **Crop pages**. **Repair** rewrites the document and cannot restore missing source material.
- **Redact** searches PDF text across the document and covers matches on rendered pages. Image-only text and unusual encodings can escape detection. Inspect every exported page before sharing sensitive material.
- Use **Protect PDF** to download a password-protected copy. **Unlock PDF** requires the existing password.

## Export a custom page order

Under **Convert & export**, type a comma-separated list in **Page range** and press Enter or click **Export page range**. Page numbers start at 1 and follow the current thumbnail order. Use `1, 3-5` to skip page 2 or `3-1, 2` to reverse a section and repeat a page. The studio checks the list before writing a new PDF. The current document stays intact.

Use up to 2,048 characters and 10,000 output pages per custom range. The other export buttons use their own selection rules.

## Pick an export

The header offers quick PDF, Word and PNG downloads. **Convert & export** adds the remaining formats. **Split pages** creates a ZIP. **Compress** renders pages as images, which can remove selectable text and may increase the size of a text-heavy file.

Word contains extracted text. Excel uses tables when available and falls back to page text. PowerPoint puts a rendered page on each slide. Keep the PDF when the original layout matters.

## Keyboard shortcuts

Click outside an input before using these keys. Substitute **⌘** for **Ctrl** on macOS.

| Keys | Action |
| --- | --- |
| Ctrl+O / Ctrl+S | Open a file / download the full PDF |
| Ctrl+Z / Ctrl+Shift+Z | Undo / redo |
| Page Up / Page Down | Previous / next page |
| R / Shift+R | Rotate right / left |
| B / Delete | Insert a blank page / delete the selection |

## Files and limits

| Task | Formats |
| --- | --- |
| Open or insert | PDF, PNG, JPEG, WebP, GIF, BMP, TIFF, TXT, CSV |
| Deliver pages | Full PDF, selected PDF, one PDF per page in a ZIP |
| Render | PNG, JPG, animated GIF |
| Extract or present | TXT, Word (DOCX), Excel (XLSX), PowerPoint (PPTX) |

The local server accepts requests up to 200 MB including upload overhead. Text extraction needs a text layer. A scanned page can be rotated or exported as an image, but Find does not run OCR.

## Running a local session

Start `python3 run.py` from the checkout and leave the terminal open. If the browser does not appear, open [127.0.0.1:8771](http://127.0.0.1:8771/). To avoid a port conflict, start `python3 run.py --no-browser --port 8871` and visit [the alternate address](http://127.0.0.1:8871/). On Windows use `py -3` in place of `python3`.

Tabs connected to one server share its working session. Use separate processes on different ports for independent projects. The server can write temporary copies to disk. Do not rely on closing a tab to remove them. Look in your browser’s download history for exports. Save your work before stopping the server with **Ctrl+C**.

## Add bookmarks and links

Enter a **Page bookmark** in **Organize** and click **Set bookmark**. Click a title to jump to that page or use **Clear** to remove it. Each page has one studio bookmark. The exported outline follows the output page order, including duplicates.

Under **Insert**, enter an HTTP or HTTPS URL and click **Add link**. The badge displays the host. A PDF reader can open the destination from the exported PDF. Review the full address in **Page annotations**.

Select an annotated page to edit a badge, signature, QR code or barcode. X and Y locate its center from the top left, and width is a percentage of the page width. Click **Apply** or **Remove annotation**. Edits affect every page listed for that mark. Undo restores it. These controls manage marks created in the current studio session.

![Add bookmarks and links](ui/annotations.png)
