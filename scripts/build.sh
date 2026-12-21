#!/bin/bash
# Builds the Cys ISO into out/, for the kind of processor it runs on. Run as root inside Debian 13, for example:
#
#   docker run --rm --privileged -v "$PWD:/cys" -w /cys debian:trixie bash scripts/build.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=/dev/null
. /etc/os-release
if [ "$(id -u)" -ne 0 ] || [ "${ID:-}:${VERSION_CODENAME:-}" != "debian:trixie" ]; then
	echo "Run this as root on Debian 13 (trixie). The command is at the top of this file." >&2
	exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install --yes --no-install-recommends live-build debootstrap ca-certificates python3

# A copy that went through Windows or a web upload can lose execute permissions.
chmod 0755 auto/config scripts/*.sh config/hooks/normal/*-cys-*.hook.* \
	config/includes.chroot_after_packages/usr/libexec/cys-* config/includes.chroot_after_packages/usr/bin/cys-*
# Files copied into the image keep their owner, and system files must belong to root.
chown -R root:root config
chmod -R u=rwX,go=rX config

# The image installs Cys's own apps as a package, so that updates can replace it.
includes=config/includes.chroot_after_packages
rm -rf "$includes/var/cache/cys"
python3 scripts/build_package.py "1~beta.${CYS_VERSION:-$(date -u +%Y%m%d%H%M)}" "$includes/var/cache/cys"

# Updates need the owner's key. Until it is there, Cys does not look for any.
if [ -f updates/cys-updates.asc ]; then
	install -D -m 0644 updates/cys-updates.asc "$includes/usr/share/keyrings/cys-updates.asc"
	install -D -m 0644 updates/cys.sources "$includes/etc/apt/sources.list.d/cys.sources"
	install -D -m 0644 updates/cys.pref "$includes/etc/apt/preferences.d/cys.pref"
	install -D -m 0644 updates/52cys-updates "$includes/etc/apt/apt.conf.d/52cys-updates"
else
	echo "No updates/cys-updates.asc, so this Cys will not update its own apps. See updates/README.md."
fi

if [ -d .build ]; then
	lb clean
fi
lb config
scripts/prepare_bootloaders.sh

# Bigger blocks, and a filter for program code on PCs, make the image smaller.
MKSQUASHFS_OPTIONS="-b 1M"
[ "$(dpkg --print-architecture)" = amd64 ] && MKSQUASHFS_OPTIONS="$MKSQUASHFS_OPTIONS -Xbcj x86"
export MKSQUASHFS_OPTIONS

mkdir -p out
lb build 2>&1 | tee out/build.log

architecture=$(dpkg --print-architecture)
name=cys-1-beta-$architecture.iso
iso=$(find . -maxdepth 1 -name "cys-$architecture*.iso" -size +0)
if [ ! -f "$iso" ]; then
	echo "The build finished without producing an ISO. See out/build.log." >&2
	exit 1
fi
mv "$iso" "out/$name"
(cd out && sha256sum "$name" > SHA256SUMS)
# The Debian source packages this image is made from, for the release's source download.
cp chroot/usr/share/cys/built-from.txt "out/built-from-$architecture.txt"
# GitHub refuses release files of 2 GiB or more.
size=$(stat -c %s "out/$name")
if [ "$size" -ge 2000000000 ]; then
	echo "::warning::The ISO is $size bytes. A release needs it under 2000000000."
fi
ls -lh out
