#!/bin/bash
# Runs inside the live system before the desktop starts.
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq 2>&1 | tail -2
apt-get install -y -qq gnome-shell-extension-arc-menu gnome-shell-extension-desktop-icons-ng papirus-icon-theme gnome-calculator gnome-calendar fonts-inter fastfetch xdg-user-dirs libglib2.0-bin 2>&1 | tail -2
tar xf /root/files.tar -C / --no-same-owner
dconf update
X=$(ls -d /usr/share/gnome-shell/extensions/arcmenu*); echo "ARC $X"; grep -h '"version\|shell-version' -A3 $X/metadata.json
gtk-update-icon-cache -fq /usr/share/icons/hicolor
ls /usr/share/applications /usr/share/gnome-shell/extensions | tr '\n' ' '; echo
dpkg -S /etc/skel/.face /etc/skel/.face.icon 2>&1; ls -la /etc/skel
grep -A12 'enum id=.*\.menulayout\|enum id=.*menu-button-app' $X/schemas/*.xml | grep -o "nick=[^ /]*" | tr '\n' ' '
grep -oE "<value[^>]*>" $X/schemas/*.xml | grep -oE "(nick|value)=[^ />]*" | tr '\n' ' ' | head -c 5000; echo
D=$(ls -d /usr/share/gnome-shell/extensions/ding*); grep -oE 'key [^>]*name="[^"]*"' $D/schemas/*.xml /usr/share/glib-2.0/schemas/*ding* 2>/dev/null | sed 's/.*name=//' | tr '\n' ' '
