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
apt-get install --yes --no-install-recommends live-build debootstrap ca-certificates

# A copy that went through Windows or a web upload can lose execute permissions.
chmod 0755 auto/config scripts/*.sh config/hooks/normal/*-cys-*.hook.* \
	config/includes.chroot_after_packages/usr/libexec/cys-* config/includes.chroot_after_packages/usr/bin/cys-*
# Files copied into the image keep their owner, and system files must belong to root.
chown -R root:root config
chmod -R u=rwX,go=rX config

if [ -d .build ]; then
	lb clean
fi
lb config
scripts/prepare_bootloaders.sh

mkdir -p out
lb build 2>&1 | tee out/build.log

architecture=$(dpkg --print-architecture)
name=cys-1-alpha-$architecture.iso
iso=$(find . -maxdepth 1 -name "cys-$architecture*.iso" -size +0)
if [ ! -f "$iso" ]; then
	echo "The build finished without producing an ISO. See out/build.log." >&2
	exit 1
fi
mv "$iso" "out/$name"
(cd out && sha256sum "$name" > SHA256SUMS)
ls -lh out
