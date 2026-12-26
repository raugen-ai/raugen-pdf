# Package Raugen PDF

The desktop build bundles the [studio interface](../raugen_pdf/web) with Python. Windows and Linux use PyInstaller. The macOS app includes a private CPython runtime. End users need a browser but do not need a separate Python installation.

## Prepare the checkout

Use Python 3.11 or later. On Linux and macOS, `make test` creates the local environment and runs the regression suite. On Windows use the [Python development commands](../README.md#develop-and-test).

If you changed [studio/app](../studio/app) or the bundled files are missing, rebuild with Node.js 22.13 or later before packaging. Run these commands from the repository root.

```bash
npm ci --prefix studio
npm run typecheck --prefix studio
npm run build --prefix studio
```

Open `python3 run.py` and check that the new toolbar and status bar appear. The included [three-page brief](https://github.com/raugen-ai/raugen-pdf/blob/main/docs/ui/studio-sample.pdf) is a small practice file.

## Build a target

| Target | Command from the repository root |
| --- | --- |
| Linux | `make package` |
| Windows in PowerShell | `.\packaging\build_windows.ps1` |
| Windows from Linux with Docker | `bash packaging/build_windows_docker.sh` |
| macOS disk images | `bash packaging/build_macos.sh` |

`make package` installs the packaging extra before invoking [build.py](build.py). Collect the finished artifacts from `dist/release/`. The two Mac images require macOS 15 or later. Each includes `raugen-pdf.app` and a shortcut to Applications.

| System | Package | Download |
| --- | --- | --- |
| Windows | `raugen-pdf.exe` | [raugen-pdf.exe](https://images.raugen.com/raugen-open-source/raugen-pdf.exe) |
| Linux | `raugen-pdf-linux` | [raugen-pdf-linux](https://images.raugen.com/raugen-open-source/raugen-pdf-linux) |
| Apple Silicon Mac | `raugen-pdf-macos-arm64.dmg` | [raugen-pdf-macos-arm64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-arm64.dmg) |
| Intel Mac | `raugen-pdf-macos-x86_64.dmg` | [raugen-pdf-macos-x86_64.dmg](https://images.raugen.com/raugen-open-source/raugen-pdf-macos-x86_64.dmg) |

## Verify a release

1. On Windows and Linux the build checks the unpacked artifact for the builder’s home and checkout paths. To repeat the Linux check, run `.venv/bin/python packaging/build_privacy.py dist/release/raugen-pdf-linux`.
2. Launch the artifact on its target system. On Linux run `chmod +x dist/release/raugen-pdf-linux` followed by `./dist/release/raugen-pdf-linux`.
3. Follow [Send only the cover and closing page](../docs/DESKTOP.md) with a disposable input. Check that the downloaded file opens correctly. Switch themes and restore the side panels from **View**.
4. Verify that the [screenshots](../docs/ui/README.md) match the packaged interface. Building locally does not publish a release.

## Publish

For a release, use the download destinations in the table above. Check the uploaded files before updating the links in the [project README](../README.md).
