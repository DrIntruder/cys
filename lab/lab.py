import base64, io, shutil, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b
iso = Path(sys.argv[1]).resolve(); w = Path(tempfile.mkdtemp(dir=".")).resolve()
def show(m, name):
    d = io.BytesIO(); m.screenshot().save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
    for i in range(0, len(t), 4000): print(f"IMG|{name}|{t[i:i+4000]}", flush=True)
p = b.PLATFORMS["amd64"]; k, i = b.extract_kernel(iso, w / "live")
with b.Machine(p, [*b.disc(iso), "-m", "10000", "-kernel", str(k), "-initrd", str(i), "-append", "boot=live components username=harry user-fullname=harry hostname=cys systemd.debug_shell=ttyS0", "-serial", f"unix:{w}/s,server=on,wait=off"], w) as m:
    sh = b.SerialShell(m.connect(w / "s")); sh.wait_ready(200); b.run_checks(sh, b.CHECKS[:1], 200); time.sleep(20)
    def r(c, t=60): s = sh.run(c, t); print(f"$ {c[:110]}\n{s[1][-2600:]}\n[{s[0]}]", flush=True); return s
    r("for n in files.tar guest.sh; do python3 -c \"import urllib.request,sys; open('/root/$n','wb').write(urllib.request.urlopen('http://10.0.2.2:8000/$n').read())\"; done; sh /root/guest.sh", 400)
    D = b.AS_USER + "DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 USER=harry HOME=/home/harry "
    def app(name, command, wait=6): sh.run(D + f"systemd-run --user --collect -q {command}"); time.sleep(wait); show(m, name)
    r(D + "systemctl --user daemon-reload; " + D + "systemctl --user start cys-alarm.path cys-usage.service; " + D + "/usr/libexec/cys-decoys; ls -la /home/harry/.ssh /home/harry/.aws; sleep 6")
    r(D + "gsettings set org.gnome.desktop.session idle-delay 0; " + D + "gsettings set org.gnome.desktop.screensaver lock-enabled false; pkill -f 'Notifications'; true")
    m.press("esc")
    for name, command in [c for c in b.CHECKS if "thief" in c[0] or "Install Guard" in c[0]]:
        r(command, 260)
    app("center", "cys-center --hacked"); r("pkill -f bin/cys-center; true"); app("center2", "cys-center", 8)
    for _ in range(22): m.press("tab"); time.sleep(.15)
    time.sleep(1); show(m, "center3"); r("pkill -f bin/cys-center; true")
    r(D + "systemd-run --user --collect -q --unit=thief --slice=app.slice /usr/libexec/cys-practice-thief; sleep 8"); show(m, "alarm")
    r("touch /run/cys/alarms/$(basename /run/cys/alarms/*.json .json).stop; sleep 1; pkill -f bin/cys-alarm; SUDO_UID=1000 apt-get install -y -q nginx-light 2>&1 | tail -1; sleep 1", 200)
    app("undo", "cys-undo", 8); m.press("tab"); m.press("tab"); m.press("ret"); time.sleep(8); show(m, "undo-page")
    r("pkill -f bin/cys-undo; sleep 20"); app("report", "cys-report"); r("pkill -f bin/cys-report; true")
    for name, command in __import__("install_test").NEW_TOOLS[1:2]: r(command, 590)
    app("kali", "cys-kali"); r("pkill -f bin/cys-kali; true")
    r(D + "systemd-run --user --collect -q cys-panic; sleep 8; nmcli networking; pgrep -fa 'cys-alarm --panic'"); show(m, "panic")
    r("loginctl unlock-sessions; sleep 4"); show(m, "panic-after"); r("free -m | head -2; nmcli networking on")
    r("cat > /tmp/r.py <<'X'\nimport sys,os\nsys.path.insert(0,'/usr/lib/cys')\nfrom cys import lab,replay\nr=lab.Report('bad-1.0.tar.gz')\nimport time\nr.steps=replay.steps([(1,'secrets','/home/harry/.ssh/id_rsa_old'),(1.4,'contacts','203.0.113.77 (port 443)'),(2,'startup','/home/harry/.config/autostart/update.desktop'),(3,'changed','/home/harry/a.jpg.locked'),(3,'deleted','/home/harry/a.jpg'),(3,'changed','/home/harry/b.jpg.locked'),(3,'deleted','/home/harry/b.jpg'),(3,'changed','/home/harry/c.jpg.locked'),(3,'deleted','/home/harry/c.jpg')],0)\nopen('/tmp/replay.html','w').write(replay.page(r))\nX\npython3 /tmp/r.py; chmod a+r /tmp/replay.html")
    app("replay", "firefox-esr --kiosk file:///tmp/replay.html", 15)
