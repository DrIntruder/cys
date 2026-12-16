#!/bin/sh
# Copies live-build's stock boot menu into config/bootloaders, then gives it the
# Cys splash and a 5-second timeout. Run from the project root.
#
# Usage: prepare_bootloaders.sh [STOCK_DIR]
set -eu

stock=${1:-/usr/share/live/build/bootloaders}
target=config/bootloaders

if [ ! -d "$stock" ]; then
	echo "prepare_bootloaders: $stock not found" >&2
	exit 1
fi

# Cosmetic problems are reported without stopping the build.
warn() {
	echo "::warning::boot menu: $1"
}

rm -rf "$target"
cp -a "$stock" "$target"

if [ -z "$(find "$target" -name 'splash.svg*' -o -name splash.png)" ]; then
	warn "no splash image to replace"
fi
find "$target" -name 'splash.svg*' -exec cp branding/splash.svg {} \;
find "$target" -name splash.png -exec cp branding/splash.png {} \;

bios=$(find "$target" -name isolinux.cfg)
if [ -n "$bios" ]; then
	for file in $bios; do
		sed -i '/^[[:space:]]*timeout[[:space:]]/Id' "$file"
		echo 'timeout 50' >> "$file"
	done
else
	warn "isolinux.cfg not found, so the BIOS menu may wait for a key"
fi

# The chosen line in the UEFI menu is only slightly brighter in the stock theme.
find "$target" -name 'theme.txt*' -exec sed -i \
	-e 's/^title-text:.*/title-text: ""/' \
	-e 's/selected_item_color *= *"[^"]*"/selected_item_color = "#c193ff"/' \
	-e 's/\([[:space:]]\)item_color *= *"[^"]*"/\1item_color = "#8a8aa8"/' {} \;

uefi=$target/grub-pc/config.cfg
if [ -f "$uefi" ]; then
	printf '\nset default=0\nset timeout=5\n' >> "$uefi"
else
	warn "grub-pc/config.cfg not found, so the UEFI menu may wait for a key"
fi
