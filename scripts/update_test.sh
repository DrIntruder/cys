#!/bin/bash
# Checks the update channel from end to end, with a key that is thrown away. Run
# as root inside Debian 13.
set -euo pipefail
cd "$(dirname "$0")/.."
export DEBIAN_FRONTEND=noninteractive
work=$(mktemp -d)
apt-get update -qq
apt-get install -y -qq --no-install-recommends python3 apt-utils gnupg unattended-upgrades ca-certificates > /dev/null

cp -r . "$work/cys"
cd "$work/cys"
rm -f updates/cys-updates.asc
bash scripts/make_update_key.sh > /dev/null
CYS_UPDATE_KEY=$(cat cys-updates-SECRET.asc)
export CYS_UPDATE_KEY
repository=$work/repository
installed() { dpkg-query -W -f '${Version}' cys-desktop; }
publish() {
	python3 scripts/build_package.py "$1" "$work/packages" > /dev/null
	bash scripts/make_repository.sh "$work/packages/cys-desktop_$1_all.deb" "$repository"
}
check() {
	if "${@:2}"; then echo "  ok      $1"; else echo "  FAILED  $1"; exit 1; fi
}

python3 scripts/build_package.py 1~alpha.1 "$work/packages" > /dev/null
apt-get install -y -qq --no-install-recommends "$work/packages/cys-desktop_1~alpha.1_all.deb" > /dev/null
check "the package installs" test "$(installed)" = 1~alpha.1
install -D -m 0644 updates/cys-updates.asc /usr/share/keyrings/cys-updates.asc
sed "s|^URIs:.*|URIs: file:$repository|" updates/cys.sources > /etc/apt/sources.list.d/cys.sources
cp updates/cys.pref /etc/apt/preferences.d/
cp updates/52cys-updates /etc/apt/apt.conf.d/

publish 1~alpha.2
chmod -R a+rX "$work"
echo "# changed by a person" >> /etc/grub.d/09_cys
apt-get update -qq
unattended-upgrade
check "an update installs by itself" test "$(installed)" = 1~alpha.2
check "a person's own change to a setting stays" grep -q "changed by a person" /etc/grub.d/09_cys

publish 1~alpha.3
sed -i 's/^Size: .*/Size: 1/' "$repository/dists/stable/main/binary-all/Packages"
gzip -kf9 "$repository/dists/stable/main/binary-all/Packages"
refused() { ! apt-get update -qq -o APT::Update::Error-Mode=any 2> "$work/why" && grep -qi "$1" "$work/why"; }
check "a changed list is refused" refused "hash sum mismatch\|unexpected size"

mkdir "$work/thief"
CYS_UPDATE_KEY=$(gpg --homedir "$work/thief" --batch --quiet --passphrase '' --quick-generate-key thief ed25519 sign never 2> /dev/null
	gpg --homedir "$work/thief" --armor --export-secret-keys)
publish 1~alpha.4
check "an update signed by someone else is refused" refused "signature\|NO_PUBKEY\|Missing key"
unattended-upgrade || true
check "nothing changed" test "$(installed)" = 1~alpha.2

CYS_UPDATE_KEY=$(cat cys-updates-SECRET.asc)
mkdir -p "$work/other/DEBIAN"
printf 'Package: sudo\nVersion: 99:1\nArchitecture: all\nMaintainer: x <x@example.org>\nDescription: x\n' > "$work/other/DEBIAN/control"
dpkg-deb --build "$work/other" "$repository/pool/sudo_99_all.deb" > /dev/null
publish 1~alpha.5
chmod -R a+rX "$work"
apt-get update -qq
check "only Cys's own package can come from here" bash -c '! apt-cache policy sudo | grep "Candidate: 99"'
unattended-upgrade
check "the next good update installs" test "$(installed)" = 1~alpha.5
echo "All checks passed."
