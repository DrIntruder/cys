export DEBIAN_FRONTEND=noninteractive
apt-get update -qq 2>&1 | tail -1
apt-get install -y -qq --no-install-recommends python3-pip python3-setuptools python3-venv python3-wheel podman crun netavark aardvark-dns passt uidmap fuse-overlayfs pipewire-bin iproute2 2>&1 | grep -iE '^E:' 
tar xf /root/files.tar -C / --no-same-owner; chmod 755 /usr/bin/cys-* /usr/libexec/cys-*; chown -R root: /usr/lib/cys
f=$(ls /etc/python3.*/sitecustomize.py); cat $f; cat /usr/share/cys/sitecustomize.py >> $f
dconf update; gtk-update-icon-cache -fq /usr/share/icons/hicolor; systemctl daemon-reload; systemctl restart polkit
systemctl enable --now cys-watch.service cys-week-facts.timer 2>&1 | tail -1; systemctl start cys-week-facts; systemctl is-active cys-watch
systemctl --global enable cys-alarm.path cys-usage.service cys-week-ready.timer 2>&1 | tail -1
echo "free: $(df -h / | tail -1)"
