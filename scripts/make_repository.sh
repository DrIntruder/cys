#!/bin/bash
# Puts cys-desktop in a signed apt repository. Needs apt-utils and gpg.
#
#   make_repository.sh PACKAGE FOLDER
#
# The signing key comes from the variable CYS_UPDATE_KEY, so it is never on a
# command line, where other programs could read it.
set -euo pipefail
package=$(realpath "$1")
mkdir -p "$2"
cd "$2"
umask 022
mkdir -p pool dists/stable/main/binary-all
cp "$package" pool/
# Only the newest three stay, so the branch does not grow for ever.
find pool -name '*.deb' | sort -V | head -n -3 | xargs -r rm --
apt-ftparchive packages pool > dists/stable/main/binary-all/Packages
gzip -kf9 dists/stable/main/binary-all/Packages
rm -f dists/stable/Release dists/stable/InRelease
release=$(mktemp)
apt-ftparchive -o APT::FTPArchive::Release::Origin=Cys -o APT::FTPArchive::Release::Label=Cys \
	-o APT::FTPArchive::Release::Suite=stable -o APT::FTPArchive::Release::Codename=stable \
	-o APT::FTPArchive::Release::Architectures=all -o APT::FTPArchive::Release::Components=main \
	release dists/stable > "$release"
mv "$release" dists/stable/Release
home=$(mktemp -d)
trap 'gpgconf --homedir "$home" --kill all; rm -rf "$home"' EXIT
printf '%s\n' "$CYS_UPDATE_KEY" | gpg --homedir "$home" --batch --quiet --import
gpg --homedir "$home" --batch --yes --clearsign --digest-algo SHA512 -o dists/stable/InRelease dists/stable/Release
chmod 0644 dists/stable/Release dists/stable/InRelease
