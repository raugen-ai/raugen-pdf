# Packaging raugen-pdf

Packaged builds include Python and Qt. Users run one binary or disk image.

| Target | Output |
| --- | --- |
| Windows | `raugen-pdf.exe` |
| macOS | `raugen-pdf.dmg` |
| Linux | `raugen-pdf-linux` |

## Linux

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[pack]"
.venv/bin/python packaging/build.py
```

The Linux build writes `dist/release/raugen-pdf-linux`.

## Windows

On Windows:

```powershell
packaging/build_windows.ps1
```

On Linux, with Docker:

```bash
packaging/build_windows_docker.sh
```

The Windows build writes `dist/release/raugen-pdf.exe`.

## macOS

On a Mac:

```bash
packaging/build_macos.sh
```

The Mac build writes `dist/release/raugen-pdf.dmg`. Open the disk image and drag **raugen-pdf** to Applications.
