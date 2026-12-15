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

LIVE = b.AS_USER + "WAYLAND_DISPLAY=wayland-0 "
with tempfile.TemporaryDirectory() as work:
    kernel, initrd = b.extract_kernel(iso, Path(work) / "live")
    serial = Path(work) / "s"
    with b.Machine(platform, [*b.disc(iso), "-kernel", str(kernel), "-initrd", str(initrd), "-append",
        "boot=live components username=harry user-fullname=harry hostname=cys systemd.debug_shell=ttyS0 systemd.unit=multi-user.target",
        "-serial", f"unix:{serial},server=on,wait=off"], work) as m:
        sh = b.SerialShell(m.connect(serial)); print("ready", sh.wait_ready(200))
        sh.run("systemctl isolate graphical.target", 60)
        print(b.run_checks(sh, b.CHECKS[:1], 120))
        time.sleep(15); show(m, "1-desktop")
        print(sh.run(LIVE + "gnome-extensions info arcmenu@arcmenu.com")[1])
        m.press("meta_l"); time.sleep(4); show(m, "2-menu"); m.press("esc"); time.sleep(2)
        m.press("meta_l"); time.sleep(3)
        for k in "calc": m.press(k); time.sleep(.3)
        time.sleep(4); show(m, "2b-search"); m.press("esc"); time.sleep(1); m.press("esc"); time.sleep(1)
        sh.run("cd /home/harry; " + LIVE + "setsid -f gnome-terminal --working-directory=/home/harry"); time.sleep(9); show(m, "3-terminal")
        sh.run(LIVE + "setsid -f nautilus"); time.sleep(8); show(m, "3b-files")
        m.command_qmp("send-key", keys=[{"type": "qcode", "data": "meta_l"}, {"type": "qcode", "data": "s"}]); time.sleep(4); show(m, "4-quick")
        print(sh.run("free -m | head -2; journalctl -b --no-pager -u 'user@*' _COMM=gnome-shell | grep -iE 'cys-desktop|JS ERROR|arcmenu' | tail")[1])
