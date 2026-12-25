# raugen-pdf

Page-level PDF operations in Rust: inspect a file, extract text that is already
present, and rearrange pages. OCR stays on the existing Python `ocrmypdf`
pipeline; this library does not recognize scans.

## Workspace

- `crates/raugen-pdf` — library
- `crates/raugen-cli` — `raugen-pdf` binary

Page numbers are 1-based. Encrypted files are refused.

## Library

```rust
use raugen_pdf::Pdf;

let mut doc = Pdf::open("in.pdf")?;
println!("{} pages", doc.page_count());
doc.select(&[3, 1, 2])?;
doc.rotate(90, Some(&[1]))?;
doc.save("out.pdf")?;

let merged = Pdf::merge([Pdf::open("a.pdf")?, Pdf::open("b.pdf")?])?;
merged.save("merged.pdf")?;
# Ok::<(), raugen_pdf::Error>(())
```

`select` is the structural primitive. Delete and reorder are selections.
Duplicate page numbers clone the page object. Inherited `/MediaBox`,
`/CropBox`, `/Resources`, and `/Rotate` are copied onto each page before the
page tree is flattened.

## CLI

```bash
cargo build --release
./target/release/raugen-pdf info in.pdf
./target/release/raugen-pdf text in.pdf --pages 1,3-5
./target/release/raugen-pdf merge -o merged.pdf a.pdf b.pdf
./target/release/raugen-pdf select -o out.pdf in.pdf 3,1,2
./target/release/raugen-pdf delete -o out.pdf in.pdf 2,4-5
./target/release/raugen-pdf rotate -o out.pdf in.pdf 90 --pages 1
./target/release/raugen-pdf split -o pages/ in.pdf
```

## Out of scope for v1

OCR, watermarks, page numbers, compression, PDF/A, rendering to images, and
Office conversion.

## License

Apache-2.0
