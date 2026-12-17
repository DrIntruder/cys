#!/usr/bin/env python3
"""Put the apps made for Cys in a Debian package, so an installed Cys can update them.

Usage: build_package.py VERSION FOLDER. Needs dpkg-deb. Writes FOLDER/cys-desktop_VERSION_all.deb.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / "config/includes.chroot_after_packages"
# Parts of the installer, starting points for new people, and one setting that Cys
# Center turns off by deleting it. An update must not bring these back.
LEFT_OUT = ("var/", "usr/share/keyrings/", "etc/apt/sources.list.d/", "etc/apt/preferences.d/", "etc/apt/apt.conf.d/52cys-updates",
            "etc/calamares/", "etc/skel/", "usr/local/", "etc/NetworkManager/conf.d/cys-site-blocking.conf",
            "usr/share/applications/cys-install.desktop", "usr/libexec/cys-install")
KEEP = ("usr/libexec/cys-install-guard",)
CONTROL = """Package: cys-desktop
Version: {version}
Architecture: all
Maintainer: Cys project <harry@users.noreply.github.com>
Section: admin
Priority: optional
Depends: python3, python3-gi, python3-pip, python3-venv, gir1.2-adw-1, gir1.2-gtk-4.0, dconf-cli, libglib2.0-bin, pkexec,
 strace, ufw, iproute2, pipewire-bin
Recommends: btrfs-progs, podman, python3-nautilus, usbguard
Homepage: https://github.com/DrIntruder/cys
Description: apps and protections made for Cys
 Cys Center, the Virus Lab, Install Guard, the decoy alarm, File Time Machine,
 and the look of the Cys desktop.
"""
POSTINST = """#!/bin/sh
set -e
if [ "$1" = configure ]; then
	dconf update || true
	gtk-update-icon-cache --force --quiet /usr/share/icons/hicolor 2> /dev/null || true
	# New services start by themselves. One that a person turned off stays off.
	for unit in {units}; do
		if deb-systemd-helper --quiet was-enabled "$unit"; then
			deb-systemd-helper enable "$unit" > /dev/null || true
		else
			deb-systemd-helper update-state "$unit" > /dev/null || true
		fi
	done
	for unit in {user_units}; do
		if deb-systemd-helper --user --quiet was-enabled "$unit"; then
			deb-systemd-helper --user enable "$unit" > /dev/null || true
		else
			deb-systemd-helper --user update-state "$unit" > /dev/null || true
		fi
	done
	# $2 is the version before this one, so this part is only for updates.
	if [ -n "$2" ]; then
		if [ -d /run/systemd/system ]; then
			systemctl daemon-reload || true
			systemctl try-restart cys-watch.service cys-usb-door.service || true
		fi
		if [ -e /boot/grub/themes/cys ]; then
			cp /usr/share/cys/boot-theme/* /boot/grub/themes/cys/
			update-grub || true
		fi
	fi
fi
"""
# The start-up picture and passphrase screen live in the initramfs.
TRIGGERS = "activate-noawait update-initramfs\n"


def wanted(name):
    return name in KEEP or not name.startswith(LEFT_OUT)


def files():
    return sorted(str(path.relative_to(FILES)) for path in FILES.rglob("*")
                  if (path.is_file() or path.is_symlink()) and "__pycache__" not in path.parts and wanted(str(path.relative_to(FILES))))


def units(folder):
    """Units that start by themselves, which are those that say when."""
    return sorted(path.name for path in (FILES / folder).glob("cys-*.*") if path.is_file() and "[Install]" in path.read_text())


def build(version, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        tree = Path(temporary) / "tree"
        size = 0
        for name in files():
            target = tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(FILES / name, target, follow_symlinks=False)
            if not target.is_symlink():
                programs = ("usr/bin/", "usr/libexec/", "etc/grub.d/", "etc/initramfs-tools/hooks/", "etc/initramfs-tools/scripts/")
                target.chmod(0o755 if name.startswith(programs) else 0o644)
                size += target.stat().st_size
        about = tree / "DEBIAN"
        about.mkdir()
        (about / "control").write_text(CONTROL.format(version=version).replace("Section:", f"Installed-Size: {size // 1024}\nSection:"))
        (about / "conffiles").write_text("".join(f"/{name}\n" for name in files() if name.startswith("etc/")))
        (about / "md5sums").write_text("".join(
            f"{hashlib.md5((tree / name).read_bytes()).hexdigest()}  {name}\n" for name in files() if not name.startswith("etc/")))
        (about / "postinst").write_text(POSTINST.replace("{units}", " ".join(units("usr/lib/systemd/system")))
                                        .replace("{user_units}", " ".join(units("usr/lib/systemd/user"))))
        (about / "postinst").chmod(0o755)
        (about / "triggers").write_text(TRIGGERS)
        for path in [tree, *tree.rglob("*")]:
            if path.is_dir():
                path.chmod(0o755)
        package = folder / f"cys-desktop_{version}_all.deb"
        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(tree), str(package)], check=True,
                       stdout=subprocess.DEVNULL)
    return package


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    os.umask(0o022)
    print(build(sys.argv[1], Path(sys.argv[2])))
