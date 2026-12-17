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
    r("for n in files.tar; do python3 -c \"import urllib.request; open('/root/$n','wb').write(urllib.request.urlopen('http://10.0.2.2:8000/$n').read())\"; done; tar xf /root/files.tar -C / --no-same-owner; systemctl restart polkit gdm3; sleep 30", 120); show(m, "greeter")
    r("pgrep -a gsd-usb; usbguard get-parameter InsertedDevicePolicy; journalctl -b --no-pager | grep -i 'usb-prot' | tail")
    n = 0
    def plug(name):
        (w / f"{name}.img").write_bytes(bytes(1 << 20))
        m.command_qmp("blockdev-add", driver="raw", **{"node-name": name, "file": {"driver": "file", "filename": str(w / f"{name}.img")}})
        m.command_qmp("device_add", driver="usb-storage", drive=name, id=f"{name}-s"); time.sleep(5)
    plug("early"); m.command_qmp("device_add", driver="usb-kbd", id="kb")
    r("for i in $(seq 1 40); do usbguard list-devices --allowed | grep -q 'USB Keyboard' && echo allowed after $i half seconds && break; sleep .5; done; usbguard list-devices | cut -c1-90")
    L = "usbguard list-devices | cut -c1-90; ls /sys/block | grep ^sd; usbguard get-parameter InsertedDevicePolicy"
    r(L); m.command_qmp("device_del", id="kb"); time.sleep(3); m.press("ret"); time.sleep(4); show(m, "pass"); words(m, "live"); m.press("ret"); time.sleep(25); show(m, "in"); r("loginctl list-sessions --no-legend; " + L)
    plug("late"); r(L); r("loginctl lock-sessions; sleep 5"); plug("locked"); r(L); r("loginctl unlock-sessions; sleep 4; usbguard get-parameter InsertedDevicePolicy; loginctl terminate-user harry; sleep 15"); plug("again"); show(m, "out"); r(L)
