import base64, io, shutil, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b
iso = Path(sys.argv[1]); P = b.PLATFORMS["amd64"]
def show(machine, name):
    data = io.BytesIO(); machine.screenshot().save(data, "JPEG", quality=75); text = base64.b64encode(data.getvalue()).decode()
    for i in range(0, len(text), 4000): print(f"IMG|{name}|{text[i:i+4000]}", flush=True)
class Small(b.Machine):
    """Two processors, like the VirtualBox settings."""
    def __init__(self, *a):
        super().__init__(*a); self.command[self.command.index("-smp") + 1] = "2"
plat = {**P, "qemu": ["qemu-system-x86_64", "-machine", "q35", "-vga", "vmware"]}
for label, extra in (("normal", "quiet splash"), ("safe", "nomodeset nosplash")):
  with tempfile.TemporaryDirectory() as work:
    kernel, initrd = b.extract_kernel(iso, Path(work) / "live"); serial = Path(work) / "s"
    with Small(plat, [*b.disc(iso), "-kernel", str(kernel), "-initrd", str(initrd), "-append",
        f"boot=live components {extra} username=harry user-fullname=harry hostname=cys systemd.debug_shell=ttyS0",
        "-serial", f"unix:{serial},server=on,wait=off"], work) as m:
        t = time.time(); sh = b.SerialShell(m.connect(serial)); print("=====", label, sh.wait_ready(200), round(time.time() - t))
        print(b.run_checks(sh, b.CHECKS[:1], 120, 2), round(time.time() - t))
        time.sleep(40); show(m, label + "-40s"); time.sleep(60); show(m, label + "-100s")
        print(sh.run("uptime; free -m; ls -l /dev/dri; dmesg | grep -iE 'vmwgfx|drm' | tail -12; top -bn1 | head -14 | tail -9; loginctl list-sessions --no-legend")[1])
        print(sh.run("journalctl -b --no-pager | grep -iE 'gnome-shell|mutter|gdm|vmwgfx' | grep -iE 'fail|error|crash|cannot|unable|killed|warn|timed' | cut -c1-260 | tail -30")[1])
