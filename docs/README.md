# Raugen PDF documentation

Assemble a report from PDFs, scans and spreadsheets saved as CSV. Review page order in the thumbnail strip, add a watermark or page numbers, then download the full document or just the pages a reviewer needs.

| Goal | Where to start |
| --- | --- |
| Launch from a checkout | [Installation and development](../README.md#run-locally) |
| Send only the cover and closing page | [Studio guide](DESKTOP.md) |
| Find a control in the dark workspace | [Screenshot gallery](ui/README.md) |
| Assemble a brief and export a proof | [Python examples and API](LIBRARY.md) |
| Distribute a build | [Packaging and local release checks](../packaging/README.md) |

## Before you start

The included [three-page brief](https://github.com/raugen-ai/raugen-pdf/blob/main/docs/ui/studio-sample.pdf) is a small practice file. The default local address is [127.0.0.1:8771](http://127.0.0.1:8771/). The packaged interface is included in this repository.

The local server accepts requests up to 200 MB including upload overhead. Text extraction needs a text layer. A scanned page can be rotated or exported as an image, but Find does not run OCR.

## Where the code lives

[Studio components](../studio/app) render the workspace. The [local server](../raugen_pdf/server.py) handles browser requests and calls the [Python engine](../raugen_pdf/engine.py). See [tests](../tests) for executable examples of supported behavior.
