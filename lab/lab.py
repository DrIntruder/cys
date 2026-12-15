"""Temporary: try desktop settings in an existing ISO and print screenshots to the log."""
import base64, io, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b

iso = Path(sys.argv[1])
platform = b.PLATFORMS["amd64"]

def show(machine, name):
    image = machine.screenshot(); data = io.BytesIO(); image.save(data, "JPEG", quality=78)
    text = base64.b64encode(data.getvalue()).decode()
    for i in range(0, len(text), 4000):
        print(f"IMG|{name}|{text[i:i+4000]}", flush=True)

LIVE = b.AS_LIVE + "WAYLAND_DISPLAY=wayland-0 "
with tempfile.TemporaryDirectory() as work:
    kernel, initrd = b.extract_kernel(iso, Path(work) / "live")
    serial = Path(work) / "s"
    with b.Machine(platform, [*b.disc(iso), "-kernel", str(kernel), "-initrd", str(initrd), "-append",
        "boot=live components username=live hostname=cys systemd.debug_shell=ttyS0 systemd.unit=multi-user.target",
        "-serial", f"unix:{serial},server=on,wait=off"], work) as m:
        sh = b.SerialShell(m.connect(serial)); print("ready", sh.wait_ready(200))
        for _ in range(30):
            if sh.run("getent hosts deb.debian.org")[0] == 0: break
            time.sleep(2)
        print(sh.run("python3 -c \"import urllib.request as u; [u.urlretrieve('http://10.0.2.2:8000/'+f,'/root/'+f) for f in ('guest.sh','files.tar')]\" && bash /root/guest.sh", 400)[1])
        sh.run("systemctl isolate graphical.target", 60)
        print(b.run_checks(sh, b.CHECKS[:1], 120))
        time.sleep(15); show(m, "1-desktop")
        print(sh.run(LIVE + "gnome-extensions info arcmenu@arcmenu.com")[1])
        SET = LIVE + "gsettings --schemadir /usr/share/gnome-shell/extensions/arcmenu@arcmenu.com/schemas set org.gnome.shell.extensions.arcmenu menu-layout "
        for layout in ("Eleven", "Enterprise", "Insider", "Elementary", "Redmond"):
            print(layout, sh.run(SET + layout)); time.sleep(3); m.press("meta_l"); time.sleep(4); show(m, "2-menu-" + layout); m.press("esc"); time.sleep(2)
        sh.run(LIVE + "setsid -f nautilus"); time.sleep(6)
        sh.run(LIVE + "sh -c 'setsid -f ptyxis || setsid -f gnome-terminal'"); time.sleep(8); show(m, "3-apps")
        print(sh.run(LIVE + "fastfetch --pipe 2>&1 | head -30")[1])
        sh.run(LIVE + "gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell --method org.freedesktop.DBus.Properties.Get org.gnome.Shell Mode")
        m.command_qmp("send-key", keys=[{"type": "qcode", "data": "meta_l"}, {"type": "qcode", "data": "s"}]); time.sleep(4); show(m, "4-quick")
        for e in ("dash-to-panel@jderose9.github.com", "arcmenu@arcmenu.com", "ding@rastersoft.com", "cys-desktop@cys"):
            print(sh.run(LIVE + f"gnome-extensions info {e} | grep -E 'State|Error|rror'")[1])
        print(sh.run("journalctl -b --no-pager | grep -iE 'cys-desktop|arcmenu|ding@|JS ERROR|extension' | tail -n 40")[1])
