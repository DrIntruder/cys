import base64, io, os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b
U = b.AS_USER + "DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 USER=harry HOME=/home/harry "
def show(m, name):
    d = io.BytesIO(); m.screenshot().save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
    for i in range(0, len(t), 4000): print(f"IMG|{name}|{t[i:i+4000]}", flush=True)
def start(iso, extra, memory="10000"):
    w = Path(tempfile.mkdtemp(dir=os.environ.get("WORK", "."))).resolve()
    p = b.PLATFORMS["amd64"]; k, i = b.extract_kernel(iso, w / "live")
    m = b.Machine(p, [*b.disc(iso), "-m", memory, *extra, "-kernel", str(k), "-initrd", str(i), "-append", "boot=live components username=harry user-fullname=harry hostname=cys systemd.debug_shell=ttyS0", "-serial", f"unix:{w}/s,server=on,wait=off"], w)
    return m, w
def ready(m, w):
    sh = b.SerialShell(m.connect(w / "s")); sh.wait_ready(200); b.run_checks(sh, b.CHECKS[:1], 200); time.sleep(20)
    def r(c, t=60):
        s = sh.run(c, t); print(f"$ {c[:150]}\n{s[1][-2600:]}\n[{s[0]}] {time.strftime('%X')}", flush=True); return s
    r("for n in files.tar guest.sh; do python3 -c \"import urllib.request,sys; open('/root/$n','wb').write(urllib.request.urlopen('http://10.0.2.2:8000/$n').read())\"; done; sh /root/guest.sh", 400)
    r(U + "gsettings set org.gnome.desktop.session idle-delay 0; " + U + "gsettings set org.gnome.desktop.screensaver lock-enabled false")
    m.press("esc")
    def user(c, t=60): return r(U + f"systemd-run --user --wait --pipe --collect -q bash -c {__import__('shlex').quote(c)}", t)
    def app(name, command, wait=8): r(U + f"systemd-run --user --collect -q {command}"); time.sleep(wait); show(m, name)
    return r, user, app

def alt(m, key): m.command_qmp("send-key", keys=[{"type": "qcode", "data": "alt"}, {"type": "qcode", "data": key}])
def words(m, text):
    for c in text: m.press(c); time.sleep(.1)
