export DEBIAN_FRONTEND=noninteractive
apt-get update -qq 2>&1 | tail -1; apt-get install -y -qq ufw strace mokutil unattended-upgrades apparmor-utils gir1.2-adw-1 gir1.2-gtk-4.0 pkexec 2>&1 | tail -2
tar xf /root/files.tar -C / --no-same-owner; chmod 755 /usr/bin/cys-* /usr/libexec/cys-*; chown -R root: /usr/lib/cys
sed -n '/^# Protections that are on/,/^systemctl enable/p' /root/hook > /root/h2; sh -e /root/h2; echo "hook part: $?"
dconf update; gtk-update-icon-cache -fq /usr/share/icons/hicolor; printf '\n. /usr/share/cys/scam-guard.bash\n' >> /home/harry/.bashrc
systemctl daemon-reload
