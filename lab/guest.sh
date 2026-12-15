#!/bin/bash
# Runs inside the live system before the desktop starts.
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq 2>&1 | tail -2
apt-get install -y -qq gnome-shell-extension-arc-menu gnome-shell-extension-desktop-icons-ng papirus-icon-theme gnome-calculator gnome-calendar fonts-inter fastfetch xdg-user-dirs libglib2.0-bin 2>&1 | tail -2
tar xf /root/files.tar -C / --no-same-owner
dconf update
X=$(ls -d /usr/share/gnome-shell/extensions/arcmenu*); echo "ARC $X"; grep -h '"version\|shell-version' -A3 $X/metadata.json
gtk-update-icon-cache -fq /usr/share/icons/hicolor
sed 's/^Icon=.*/Icon=cys-files/; /^\[Desktop Action/,$d' /usr/share/applications/org.gnome.Nautilus.desktop > /usr/local/share/applications/org.gnome.Nautilus.desktop
cp /usr/share/cys/avatar.png /etc/skel/.face; printf '\n# Show the Cys summary in new terminal windows\nif [ -t 1 ] && [ -z "$CYS_SHOWN" ]; then\n\texport CYS_SHOWN=1\n\tfastfetch\nfi\n' >> /etc/skel/.bashrc
U=$(id -nu 1000); cp -rT /etc/skel /home/$U; chown -R $U: /home/$U; chfn -f $U $U
(cd $X && tar cz *.js menulayouts/enterprise.js menulayouts/baseMenuLayout.js stylesheet.css 2>/dev/null | base64 -w 4000 | sed 's/^/ARC|/')
