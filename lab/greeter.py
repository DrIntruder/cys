import sys, time
from pathlib import Path
from common import *
import common
w = Path(tempfile.mkdtemp(dir=os.environ["WORK"])).resolve(); iso = Path(sys.argv[1]).resolve()
p = b.PLATFORMS["amd64"]; k, i = b.extract_kernel(iso, w / "live")
(w / "stick.img").write_bytes(bytes(1 << 20))
with b.Machine(p, [*b.disc(iso), "-m", "6000", "-device", "qemu-xhci,id=x", "-kernel", str(k), "-initrd", str(i), "-append", "boot=live components username=harry noautologin hostname=cys systemd.debug_shell=ttyS0", "-serial", f"unix:{w}/s,server=on,wait=off"], w) as m:
    sh = b.SerialShell(m.connect(w / "s")); sh.wait_ready(200); time.sleep(45); show(m, "greeter")
    def r(c, t=60):
        s = sh.run(c, t); print(f"$ {c[:200]}\n{s[1][-5000:]}\n[{s[0]}]", flush=True)
    r("loginctl list-sessions; ps aux | grep -E 'gsd-|gnome-session' | cut -c1-150; tail -8 /etc/gdm3/greeter.dconf-defaults; id Debian-gdm; ls /var/lib/gdm3 -a")
    r("ls /usr/lib/systemd/user | grep -i usbprot; find / -xdev -path '*gnome-login*' 2>/dev/null; cat /usr/lib/systemd/user/gnome-session@gnome-login.target.d/*; cat /usr/share/gnome-session/sessions/gnome-login.session")
    r("cat /etc/dconf/profile/gdm /usr/share/dconf/profile/gdm; ls /usr/share/gdm /usr/share/gdm/dconf 2>&1; grep -rn gdm /usr/share/polkit-1/rules.d /etc/polkit-1/rules.d; cat /usr/share/polkit-1/rules.d/*usb* /etc/polkit-1/rules.d/*usb* /usr/share/polkit-1/rules.d/*settings-daemon*")
    g = "U=$(loginctl show-session $(loginctl list-sessions --no-legend | awk '/gdm/{print $1; exit}') -p User --value); N=$(id -nu $U); G=\"runuser -u $N -- env XDG_RUNTIME_DIR=/run/user/$U DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$U/bus DCONF_PROFILE=gdm HOME=/var/lib/gdm3\"; "
    r(g + "echo $N; $G gsettings get org.gnome.desktop.privacy usb-protection; $G gsettings get org.gnome.desktop.privacy usb-protection-level; $G systemctl --user list-units --all | grep -i 'usb\\|gsd\\|Settings' ; journalctl -b --no-pager | grep -i 'usb-prot\\|usbguard' | tail -5 | cut -c1-200; usbguard get-parameter InsertedDevicePolicy")
    r(g + "$G gdbus call --system --dest org.usbguard1 --object-path /org/usbguard1 --method org.usbguard1.getParameter InsertedDevicePolicy; $G gdbus call --system --dest org.usbguard1 --object-path /org/usbguard1 --method org.usbguard1.setParameter InsertedDevicePolicy block; usbguard get-parameter InsertedDevicePolicy; usbguard set-parameter InsertedDevicePolicy apply-policy")
    r(g + "$G systemctl --user start org.gnome.SettingsDaemon.UsbProtection.target org.gnome.SettingsDaemon.UsbProtection.service; sleep 5; $G systemctl --user status org.gnome.SettingsDaemon.UsbProtection.service --no-pager | tail -12; usbguard get-parameter InsertedDevicePolicy; pgrep -a gsd-usb")
    r("cat /usr/lib/systemd/user/org.gnome.SettingsDaemon.UsbProtection.*; cat /etc/xdg/autostart/org.gnome.SettingsDaemon.UsbProtection.desktop")
