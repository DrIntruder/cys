import subprocess, sys, time
from common import *
import install_test as t
t.slow = 4; t.PASSWORD = "live"
w = Path(tempfile.mkdtemp(dir=".")).resolve(); iso = Path(sys.argv[1]).resolve()
import shutil
subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", w / "disk.qcow2", "10G"], check=True)
v = shutil.copy(b.PLATFORMS["arm64"]["uefi"][1], w / "v.fd"); k, i = b.extract_kernel(iso, w / "live")
t0 = time.monotonic()
def say(*a): print(f"[{time.monotonic()-t0:5.0f}]", *a, flush=True)
with t.Computer("arm64", [*b.disc(iso), "-kernel", str(k), "-initrd", str(i), "-append", "boot=live components username=harry noautologin hostname=cys console=tty0 systemd.debug_shell=ttyAMA0"], w, w / "disk.qcow2", v) as m:
    sh = b.SerialShell(m.connect(m.serial), True); say("ready", sh.wait_ready(900))
    b.run_checks(sh, [("the sign-in screen appeared", "pgrep -u Debian-gdm gnome-shell")], 900); say("greeter process"); show(m, "a0"); t.pause(10); show(m, "a1")
    problems = []; t.check_usb_before_sign_in(m, sh, problems); say(problems, sh.run("usbguard list-devices | cut -c1-110; uptime", 60)[1]); show(m, "a2")
    for n in range(4):
        m.press("esc"); t.pause(2); m.press("esc"); t.pause(1); m.press("ret"); t.pause(3); show(m, f"b{n}-asked")
        m.write("live"); show(m, f"b{n}-typed"); m.press("ret"); t.pause(15); show(m, f"b{n}-after")
        s = sh.run(t.INSTALLED[0][1], 60); say("try", n, s[0], sh.run("journalctl -b --no-pager | grep -iE 'gdm-password|pam_unix|usbguard.*(Keyb|block)' | tail -5 | cut -c1-200; usbguard list-devices | cut -c1-90; uptime", 90)[1])
        if s[0] == 0: break
