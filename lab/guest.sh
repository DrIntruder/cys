tar xf /root/files.tar -C / --no-same-owner; chmod 755 /usr/bin/cys-* /usr/libexec/cys-*; chown -R root: /usr/lib/cys
dconf update; systemctl daemon-reload; systemctl restart cys-watch; systemctl is-active cys-watch
