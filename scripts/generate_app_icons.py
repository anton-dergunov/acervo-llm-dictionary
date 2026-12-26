#!/usr/bin/env python3
"""Build the two Mac apps' asset catalogues from Acervo's approved optical-size exports."""

from __future__ import annotations

import shutil
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ICONS = ROOT / "assets" / "brand" / "acervo" / "dist"
# Acervo Desktop is installed beside the self-hosted Acervo, so its icon is the same artwork on another
# ground (`generate_acervo_icons.py`).
CATALOGUES = {
    ROOT / "macos" / "Resources" / "Assets.xcassets": ICONS,
    ROOT / "macos" / "DesktopResources" / "Assets.xcassets": ICONS / "desktop",
}
SOURCES = {
    "icon_16x16.png": "favicon-16.png",
    "icon_16x16@2x.png": "favicon-32.png",
    "icon_32x32.png": "favicon-32.png",
    "icon_32x32@2x.png": "favicon-64.png",
    "icon_128x128.png": "icon-128.png",
    "icon_128x128@2x.png": "icon-256.png",
    "icon_256x256.png": "icon-256.png",
    "icon_256x256@2x.png": "icon-512.png",
    "icon_512x512.png": "icon-512.png",
    "icon_512x512@2x.png": "icon-1024.png",
}


def build(output: Path, icons: Path) -> None:
    iconset = output / "AppIcon.appiconset"
    if output.exists():
        shutil.rmtree(output)
    iconset.mkdir(parents=True)
    for destination, source in SOURCES.items():
        shutil.copyfile(icons / source, iconset / destination)
    (output / "Contents.json").write_text(json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n")
    images = []
    for size in (16, 32, 128, 256, 512):
        images.append({"filename": f"icon_{size}x{size}.png", "idiom": "mac", "scale": "1x", "size": f"{size}x{size}"})
        images.append({"filename": f"icon_{size}x{size}@2x.png", "idiom": "mac", "scale": "2x", "size": f"{size}x{size}"})
    (iconset / "Contents.json").write_text(json.dumps({"images": images, "info": {"author": "xcode", "version": 1}}, indent=2) + "\n")
    print(f"Generated {output.relative_to(ROOT)}")


def main() -> None:
    for output, icons in CATALOGUES.items():
        build(output, icons)


if __name__ == "__main__":
    main()
