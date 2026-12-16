import base64, io, sys, tempfile, time, copy
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b
iso = Path(sys.argv[1]).resolve()
def show(m, name):
    d = io.BytesIO(); m.screenshot().save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
    for i in range(0, len(t), 4000): print(f"IMG|{name}|{t[i:i+4000]}", flush=True)
for size, mem in (((1024, 768), 4096), ((1920, 1080), 8192)):
    w = Path(tempfile.mkdtemp(dir=".")).resolve()
    p = copy.deepcopy(b.PLATFORMS["amd64"]); p["qemu"][-1] = f"virtio-vga,xres={size[0]},yres={size[1]}"
    k, i = b.extract_kernel(iso, w / "live")
    with b.Machine(p, [*b.disc(iso), "-m", str(mem), "-kernel", str(k), "-initrd", str(i), "-append",
        "boot=live components username=harry user-fullname=harry hostname=cys systemd.debug_shell=ttyS0", "-serial", f"unix:{w}/s,server=on,wait=off"], w) as m:
        sh = b.SerialShell(m.connect(w / "s")); sh.wait_ready(200); b.run_checks(sh, b.CHECKS[:1], 200); time.sleep(22)
        n = size[0]; show(m, f"{n}-desktop")
        D = b.AS_USER + "DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 USER=harry HOME=/home/harry "
        print(n, sh.run(D + "/usr/libexec/cys-light-mode status; free -m | head -2; " + D + "gsettings get org.gnome.desktop.interface enable-animations; ls /usr/lib/firmware | wc -l; ls -d /usr/lib/firmware/{iwlwifi,rtw88,ath10k,mediatek,amdgpu,i915} /usr/lib/firmware/iwlwifi-* 2>/dev/null | wc -l; dpkg -l 'firmware-*' '*-microcode' | grep ^ii | awk '{print $2}' | tr '\\n' ' '", 60)[1])
        for app, wait in (("cys-center", 8), ("cys-time-machine", 8), ("gnome-software", 45)):
            sh.run(D + f"setsid -f {app} >/tmp/{app}.log 2>&1"); time.sleep(wait); show(m, f"{n}-{app}"); sh.run(f"pkill -f {app}; sleep 1; cat /tmp/{app}.log")
        print(sh.run("journalctl -b -p err --no-pager | tail -25 | cut -c1-200")[1])
