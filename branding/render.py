#!/usr/bin/env python3
"""Render the Cys artwork. Needs rsvg-convert and the Poppins font.

The results are committed, so only run this after changing the artwork.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARE = ROOT / "config/includes.chroot_after_packages/usr/share"
MARK = "\n".join((ROOT / "branding/mark.svg").read_text().splitlines()[1:-1])

THEMES = {  # background, then rings from the outside in
    "dark": ("#0d242c", ["#102c35", "#13353f", "#173f4a", "#1c4b57", "#225a66"]),
    "light": ("#12303a", ["#183f4b", "#20525e", "#2b6873", "#3a818a", "#4f9da2"]),
}


def png(svg, path, width, height):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height), "-o", str(path)],
                   input=svg.encode(), check=True)


def wallpaper(name):
    background, rings = THEMES[name]
    circles = "".join(
        f'<circle cx="2010" cy="1120" r="{1500 - 270 * i}" fill="{colour}"/>'
        for i, colour in enumerate(rings))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2560 1440">'
            f'<rect width="2560" height="1440" fill="{background}"/>{circles}'
            f'<circle cx="2010" cy="1120" r="96" fill="#f2b84b"/></svg>')


def splash(width, height, mark):
    x, y = (width - mark) / 2, height * 0.07
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'<rect width="{width}" height="{height}" fill="#0d242c"/>'
            f'<svg x="{x}" y="{y}" width="{mark}" height="{mark}" viewBox="0 0 128 128">{MARK}</svg></svg>')


def watermark():
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 330 128">'
            f'<svg width="128" height="128">{MARK}</svg>'
            f'<text x="146" y="90" font-family="Poppins" font-weight="600" font-size="76" '
            f'fill="#f4efe4">Cys</text></svg>')


for theme in THEMES:
    png(wallpaper(theme), SHARE / f"backgrounds/cys/cys-{theme}.png", 2560, 1440)
png(watermark(), SHARE / "plymouth/themes/cys/watermark.png", 165, 64)
(ROOT / "branding/splash.svg").write_text(splash(640, 480, 88) + "\n")
png(splash(640, 480, 88), ROOT / "branding/splash.png", 640, 480)
