#!/usr/bin/env python3
"""Make every app icon size from one source image (interface rule 46).

Usage:
    python3 tools/app_icons.py SOURCE.png OUT_DIR --name "App name" [--short-name App]
        [--background "#0a120e"] [--theme "#0a120e"] [--svg MARK.svg] [--small MARK.png]
        [--url-prefix /static/icons/]

SOURCE is a square PNG of at least 512 x 512 px: the head icon or mark of the app's artwork.
--small names a simpler square PNG (at least 512 px) for the 16, 32 and 48 px favicons, for an
app icon whose detail does not read that small (MegaVibe: the umbrella without "MV").
OUT_DIR receives:

    favicon-16.png, favicon-32.png, favicon.ico (16, 32, 48)
    apple-touch-icon.png      180 px, flattened on the background colour
    icon-192.png, icon-512.png
    icon-maskable-512.png     the image at 80 % on the background, inside the maskable safe zone
    icon.svg                  only when --svg is given (copied as is)
    manifest.webmanifest      name, colours and the icons above
    head.html                 the <link> tags for every page, sign-in and error pages included

Needs Pillow (`pip install pillow`); the rest of the design system stays standard library only.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import sys


def _hex(colour: str) -> tuple[int, int, int, int]:
    c = colour.lstrip("#")
    if len(c) != 6:
        raise SystemExit(f"colour must be #rrggbb: {colour!r}")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255


def make_icons(source: pathlib.Path, out: pathlib.Path, *, name: str, short_name: str,
               background: str, theme: str, svg: pathlib.Path | None = None,
               url_prefix: str = "", small: pathlib.Path | None = None) -> list[str]:
    from PIL import Image  # imported here so the module loads without Pillow

    def load(path: pathlib.Path) -> Image.Image:
        im = Image.open(path).convert("RGBA")
        if im.width != im.height:
            raise SystemExit(f"source must be square, got {im.width} x {im.height}")
        if im.width < 512:
            raise SystemExit(f"source must be at least 512 px, got {im.width}")
        return im

    img = load(source)
    small_img = load(small) if small is not None else img
    out.mkdir(parents=True, exist_ok=True)
    bg = _hex(background)
    lanczos = Image.Resampling.LANCZOS

    def sized(px: int, im: Image.Image | None = None) -> Image.Image:
        return (im or img).resize((px, px), lanczos)

    def flat(px: int, scale: float = 1.0) -> Image.Image:
        base = Image.new("RGBA", (px, px), bg)
        inner = round(px * scale)
        off = (px - inner) // 2
        base.alpha_composite(sized(inner), (off, off))
        return base.convert("RGB")

    written = []
    for px in (16, 32):
        sized(px, small_img).save(out / f"favicon-{px}.png", optimize=True)
        written.append(f"favicon-{px}.png")
    sized(48, small_img).save(out / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    written.append("favicon.ico")
    flat(180).save(out / "apple-touch-icon.png", optimize=True)
    written.append("apple-touch-icon.png")
    for px in (192, 512):
        sized(px).save(out / f"icon-{px}.png", optimize=True)
        written.append(f"icon-{px}.png")
    flat(512, 0.8).save(out / "icon-maskable-512.png", optimize=True)
    written.append("icon-maskable-512.png")

    icons = [
        {"src": f"{url_prefix}icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": f"{url_prefix}icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": f"{url_prefix}icon-maskable-512.png", "sizes": "512x512", "type": "image/png",
         "purpose": "maskable"},
    ]
    head = []
    if svg is not None:
        shutil.copyfile(svg, out / "icon.svg")
        written.append("icon.svg")
        icons.append({"src": f"{url_prefix}icon.svg", "sizes": "any", "type": "image/svg+xml"})
        head.append(f'<link rel="icon" href="{url_prefix}icon.svg" type="image/svg+xml">')
    head += [
        f'<link rel="icon" href="{url_prefix}favicon-32.png" sizes="32x32" type="image/png">',
        f'<link rel="icon" href="{url_prefix}favicon-16.png" sizes="16x16" type="image/png">',
        f'<link rel="apple-touch-icon" href="{url_prefix}apple-touch-icon.png">',
        f'<link rel="manifest" href="{url_prefix}manifest.webmanifest">',
        f'<meta name="theme-color" content="{theme}">',
    ]
    manifest = {"name": name, "short_name": short_name, "display": "standalone",
                "background_color": background, "theme_color": theme, "icons": icons}
    (out / "manifest.webmanifest").write_text(json.dumps(manifest, indent=2) + "\n")
    (out / "head.html").write_text("\n".join(head) + "\n")
    written += ["manifest.webmanifest", "head.html"]
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", type=pathlib.Path)
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--short-name")
    ap.add_argument("--background", default="#0a120e")
    ap.add_argument("--theme")
    ap.add_argument("--svg", type=pathlib.Path)
    ap.add_argument("--small", type=pathlib.Path)
    ap.add_argument("--url-prefix", default="")
    a = ap.parse_args(argv)
    files = make_icons(a.source, a.out, name=a.name, short_name=a.short_name or a.name,
                       background=a.background, theme=a.theme or a.background, svg=a.svg,
                       url_prefix=a.url_prefix, small=a.small)
    print("\n".join(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
