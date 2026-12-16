#!/usr/bin/env python3
"""Render the Cys artwork. Needs rsvg-convert, gcc, numpy, opencv and the Inter font.

The results are committed, so only run this after changing the artwork.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRANDING = ROOT / "branding"
SHARE = ROOT / "config/includes.chroot_after_packages/usr/share"
WORDMARK = "\n".join((BRANDING / "wordmark.svg").read_text().splitlines()[1:-1])


def png(source, path, width, height):
    subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height), "-o", str(path)],
                   input=source.encode(), check=True)


def splash(width, height, logo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><rect width="{width}" height="{height}" fill="#070a20"/>'
            f'<svg x="{(width - logo) / 2}" y="{height * 0.08}" width="{logo}" height="{logo * 212 / 740}" '
            f'viewBox="26 28 740 212">{WORDMARK}</svg></svg>')


backgrounds = SHARE / "backgrounds/cys"
subprocess.run([sys.executable, BRANDING / "wallpaper.py", backgrounds / "cys.jpg", backgrounds / "cys-plain.jpg"],
               check=True)
shutil.copy(BRANDING / "mark.svg", SHARE / "icons/hicolor/scalable/apps/cys.svg")
png((BRANDING / "avatar.svg").read_text(), SHARE / "cys/avatar.png", 256, 256)
png((BRANDING / "wordmark.svg").read_text(), SHARE / "plymouth/themes/cys/watermark.png", 224, 64)
(BRANDING / "splash.svg").write_text(splash(640, 480, 230) + "\n")
png(splash(640, 480, 230), BRANDING / "splash.png", 640, 480)
png(splash(1280, 800, 380), SHARE / "cys/boot-theme/background.png", 1280, 800)
installer = ROOT / "config/includes.chroot_after_packages/etc/calamares/branding/cys"
png((BRANDING / "mark.svg").read_text(), installer / "logo.png", 256, 256)
png((BRANDING / "wordmark.svg").read_text(), installer / "welcome.png", 520, 149)
for name, shape in {
    "tick": '<path d="M3 9.5l4 4 8-9" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>',
    "dot": '<circle cx="9" cy="9" r="4" fill="#fff"/>',
}.items():
    png(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 18 18">{shape}</svg>', installer / f"{name}.png", 36, 36)
png('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><rect width="1" height="1" fill="#6a2bf0"/></svg>',
    SHARE / "cys/boot-theme/select_c.png", 16, 16)
