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
    b.run_checks(sh, [("the sign-in screen appeared", "pgrep -u Debian-gdm gnome-shell")], 900); time.sleep(420); show(m, "asleep")
    problems = []; n0 = time.monotonic(); t.sign_in(m, sh, 900, problems); show(m, "after"); say(problems, "took", time.monotonic() - n0, "signed in:", sh.run(t.INSTALLED[0][1], 60)[0])
