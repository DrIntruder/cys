#!/bin/bash
# Downloads the Debian source code of everything in a Cys image. Run as root
# inside Debian 13:
#
#   collect_sources.sh FOLDER built-from-amd64.txt built-from-arm64.txt
#
# Each list holds "source-package version" lines, written while the image was
# built. What deb.debian.org no longer has comes from snapshot.debian.org.
set -euo pipefail
folder=$(realpath -m "$1")
shift
export DEBIAN_FRONTEND=noninteractive
mkdir -p "$folder/debian"
sort -u "$@" > "$folder/built-from.txt"

cat > /etc/apt/sources.list.d/cys-source.sources <<'SOURCES'
Types: deb-src
URIs: http://deb.debian.org/debian
Suites: trixie trixie-updates
Components: main non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg

Types: deb-src
URIs: http://security.debian.org/debian-security
Suites: trixie-security
Components: main non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
SOURCES
apt-get update -qq
apt-get install -y -qq --no-install-recommends dpkg-dev python3 ca-certificates > /dev/null

cd "$folder/debian"
# Fifty at a time is quick. If one of them is gone, try those fifty one by one.
missing=$folder/missing.txt
: > "$missing"
mapfile -t wanted < <(awk '{print $1 "=" $2}' "$folder/built-from.txt")
for ((i = 0; i < ${#wanted[@]}; i += 50)); do
	group=("${wanted[@]:i:50}")
	if ! apt-get source --download-only -qq "${group[@]}" > /dev/null 2>&1; then
		for one in "${group[@]}"; do
			apt-get source --download-only -qq "$one" > /dev/null 2>&1 || echo "$one" >> "$missing"
		done
	fi
done
echo "deb.debian.org had $(( ${#wanted[@]} - $(wc -l < "$missing") )) of ${#wanted[@]} source packages."
python3 "$(dirname "$(realpath "$0")")/snapshot_sources.py" "$missing" "$folder/debian"

cat > "$folder/README.txt" <<'WORDS'
The source code of the Debian software in Cys

debian/          every source package, as Debian publishes it (.dsc, .orig.tar and .debian.tar files)
built-from.txt   the source packages and versions that the ISO files were built from

To unpack one package: dpkg-source -x debian/NAME_VERSION.dsc
Cys's own files are in the "Source code" downloads of the same release.
WORDS
du -sh "$folder"
