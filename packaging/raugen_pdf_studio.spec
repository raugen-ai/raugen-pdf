# -*- mode: python ; coding: utf-8 -*-

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_dynamic_libs

ROOT = Path(SPECPATH).resolve().parent
ICON_DIR = ROOT / "packaging" / "icons"
APP_NAME = "raugen-pdf"

datas = []
binaries = []
hiddenimports = [
    "pypdfium2",
    "pypdfium2_raw",
    "pdfplumber",
    "pdfminer",
    "docx",
    "pptx",
    "openpyxl",
    "qrcode",
    "barcode",
    "raugen_pdf.server",
    "raugen_pdf.studio",
]

datas.append((str(ROOT / "raugen_pdf" / "web"), "raugen_pdf/web"))

for package in (
    "pypdfium2",
    "pypdfium2_raw",
    "pdfplumber",
    "pdfminer",
    "pypdf",
    "PIL",
    "reportlab",
    "docx",
    "pptx",
    "openpyxl",
    "qrcode",
    "barcode",
):
    collected = collect_all(package)
    datas += collected[0]
    binaries += collected[1]
    hiddenimports += collected[2]

datas += collect_data_files("pypdfium2")
binaries += collect_dynamic_libs("pypdfium2")

icon = None
if (ICON_DIR / "studio.ico").exists():
    icon = str(ICON_DIR / "studio.ico")
elif (ICON_DIR / "studio.icns").exists():
    icon = str(ICON_DIR / "studio.icns")

a = Analysis(
    [str(ROOT / "raugen_pdf" / "__main__.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "pytest",
        "PySide6",
    ],
    noarchive=False,
)
from PyInstaller.config import CONF

sys.path.insert(0, str(ROOT / "packaging"))
from build_privacy import sanitize_analysis

sanitize_analysis(a, CONF["workpath"], CONF["code_cache"])
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    icon=icon,
)

if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name=f"{APP_NAME}.app",
        icon=str(ICON_DIR / "studio.icns") if (ICON_DIR / "studio.icns").exists() else icon,
        bundle_identifier="ai.raugen.raugen-pdf",
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": "0.1.0",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "12.0",
        },
    )
