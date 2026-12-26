#!/usr/bin/env python3
"""Generate Acervo's micro icon family, and Acervo Desktop's icons; larger approved artwork is preserved."""

from __future__ import annotations

import io
import shutil
from pathlib import Path

import cairosvg
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "brand" / "acervo" / "source"
DIST = ROOT / "assets" / "brand" / "acervo" / "dist"


def render(source: Path, size: int) -> Image.Image:
    png = cairosvg.svg2png(url=str(source), output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def save(image: Image.Image, path: Path) -> None:
    image.save(path, format="PNG", optimize=True)


def recolour(source: Path, destination: Path) -> None:
    """The same artwork with its blue ground turned green; the book, the pages and the tiles keep
    their colours. A quarter of Pillow's hue circle around the ground's own hue is what turns."""
    image = Image.open(source).convert("RGBA")
    hue, saturation, value = image.convert("RGB").convert("HSV").split()
    hue = hue.point(lambda each: each - 30 if 135 <= each <= 180 else each)
    turned = Image.merge("HSV", (hue, saturation, value)).convert("RGB")
    turned.putalpha(image.getchannel("A"))
    save(turned, destination)


def main() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    micro = SOURCE / "favicon-micro.svg"

    small_images: dict[int, Image.Image] = {}
    for size in (16, 24, 32):
        small_images[size] = render(micro, size)
        save(small_images[size], DIST / f"favicon-{size}.png")

    existing_48 = Image.open(DIST / "favicon-48.png").convert("RGBA")
    existing_48.save(
        DIST / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48)],
        append_images=[small_images[16], small_images[32]],
    )
    shutil.copyfile(micro, DIST / "favicon.svg")

    (DIST / "desktop").mkdir(exist_ok=True)
    for name in ("favicon-16", "favicon-32", "favicon-64", "icon-128", "icon-256", "icon-512", "icon-1024"):
        recolour(DIST / f"{name}.png", DIST / "desktop" / f"{name}.png")

    print(f"Generated Acervo micro icons in {DIST.relative_to(ROOT)}; larger artwork unchanged")


if __name__ == "__main__":
    main()
