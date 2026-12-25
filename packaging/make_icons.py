"""Generate the studio app icons used by the packaged builds."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
ICON_DIR = ROOT / "icons"
SIZES = (16, 32, 48, 64, 128, 256, 512, 1024)


def draw_icon(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    radius = max(3, size // 6)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=(9, 9, 11, 255))
    inset = max(2, size // 8)
    mark = max(4, size // 5)
    draw.rounded_rectangle(
        (inset, inset, inset + mark, inset + mark),
        radius=max(1, mark // 4),
        fill=(239, 68, 68, 255),
    )
    page_left = inset + mark // 2
    page_top = inset + mark
    page_right = size - inset
    page_bottom = size - inset
    draw.rounded_rectangle(
        (page_left, page_top, page_right, page_bottom),
        radius=max(1, size // 18),
        fill=(244, 244, 245, 255),
    )
    line_y = page_top + max(3, size // 10)
    line_gap = max(2, size // 14)
    for index in range(3):
        y = line_y + index * line_gap
        if y + 1 >= page_bottom - 2:
            break
        draw.rectangle((page_left + size // 16, y, page_right - size // 16, y + max(1, size // 48)), fill=(82, 82, 91, 255))
    return image


def main() -> None:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    images = [draw_icon(size) for size in SIZES]
    images[-2].save(ICON_DIR / "studio.png")
    images[-2].save(
        ICON_DIR / "studio.ico",
        format="ICO",
        sizes=[(size, size) for size in (16, 32, 48, 64, 128, 256)],
    )
    iconset = ICON_DIR / "studio.iconset"
    iconset.mkdir(exist_ok=True)
    for size in (16, 32, 128, 256, 512):
        draw_icon(size).save(iconset / f"icon_{size}x{size}.png")
        draw_icon(size * 2).save(iconset / f"icon_{size}x{size}@2x.png")
    print(f"Wrote icons in {ICON_DIR}")


if __name__ == "__main__":
    main()
