# Raugen PDF workspace

These screenshots show the bundled studio in dark mode at 1440 × 900. [Open the studio guide](../DESKTOP.md) for step-by-step instructions.

## Organize

The first page of the brief fitted between page thumbnails and page properties.

![The first page of the brief fitted between page thumbnails and page properties](studio.png)

## Insert

Watermark, page numbering and stamp controls beside the page.

![Watermark, page numbering and stamp controls beside the page](add.png)

## Document

Page size, cropping, redaction and protection controls.

![Page size, cropping, redaction and protection controls](document.png)

## Convert & export

Full and selected PDF downloads alongside image and Office exports.

![Full and selected PDF downloads alongside image and Office exports](export.png)

## Find

Lines matching “workspace” in the extracted text.

![Lines matching “workspace” in the extracted text](chat.png)

## Refresh the gallery

Use the [three-page sample](studio-sample.pdf) and a dedicated empty session. Run `python3 run.py --no-browser --port 8871` in the repository root. In a second terminal at the same location, install the optional capture dependency and run the [script](../capture_screenshots.cjs).

```bash
npm install --no-save --package-lock=false --prefix .venv/capture playwright
.venv/capture/node_modules/.bin/playwright install chromium
NODE_PATH="$PWD/.venv/capture/node_modules" node docs/capture_screenshots.cjs 8871
```

These commands use a POSIX shell. Set `CHROMIUM_PATH` to use an existing Chromium executable. Review the five PNGs before committing. Stop the dedicated session with **Ctrl+C**.

## Add bookmarks and links

![Add bookmarks and links](annotations.png)
