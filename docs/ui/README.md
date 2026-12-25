# Desktop screenshots

These images show the RauGen PDF Editing Studio running on Linux with Qt Widgets. They are full application captures of [`studio-sample.pdf`](studio-sample.pdf).

| Screenshot | What it shows |
| --- | --- |
| [studio.png](studio.png) | Three-page sample, selected first page, Page inspector |
| [add.png](add.png) | Watermark and page numbers on the Add tab |
| [document.png](document.png) | Page size, compression, and compare controls |
| [export.png](export.png) | Image and Office export actions |
| [chat.png](chat.png) | Search of extracted text for `studio` |

To reproduce the views:

```bash
.venv/bin/python docs/capture_screenshots.py
```

The script writes a three-page sample PDF, opens it in the studio, and grabs the window for each properties tab. These Linux captures do not verify native macOS or Windows behavior.
