#!/bin/bash
# Makes the key that signs updates for Cys's own apps. See updates/README.md.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -e updates/cys-updates.asc ]; then
	echo "There is already a key in updates/cys-updates.asc. A new one would stop updates for every Cys installed so far." >&2
	exit 1
fi
umask 077
home=$(mktemp -d)
trap 'gpgconf --homedir "$home" --kill all; rm -rf "$home"' EXIT
gpg --homedir "$home" --batch --quiet --passphrase '' --quick-generate-key "Cys updates" ed25519 sign never
gpg --homedir "$home" --armor --export > updates/cys-updates.asc
chmod 0644 updates/cys-updates.asc
gpg --homedir "$home" --armor --export-secret-keys > cys-updates-SECRET.asc
cat <<'WORDS'
Made two files:
  updates/cys-updates.asc   the public half. Commit this one.
  cys-updates-SECRET.asc    the secret half. Never commit or share it.
Next: put the secret half in GitHub as CYS_UPDATE_KEY, as updates/README.md explains.
WORDS
