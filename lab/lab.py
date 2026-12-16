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
    app("center", "cys-center")
    r(D + "systemd-run --user --collect -q --unit=thief --slice=app.slice /usr/libexec/cys-practice-thief; sleep 5; cat /run/cys/alarms/*.json; cat /sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service/app.slice/thief.service/cgroup.freeze; journalctl -u cys-watch --no-pager | tail -5; " + D + "systemctl --user --no-pager status cys-alarm.path cys-alarm.service | head -20")
    show(m, "alarm")
    r("n=$(basename /run/cys/alarms/*.json .json); " + D + "systemd-run --user --collect -q --wait --pipe pkexec /usr/libexec/cys-alarm-stop $n; echo pkexec $?; sleep 2; ls /run/cys/alarms; pgrep -fa practice-thief; pkill -f bin/cys-alarm; pkill -f cys-center")
    r("mkdir -p /tmp/b/bad-1.0/bad; printf 'import os,socket\\nfrom setuptools import setup\\nsetup(name=\"bad\",version=\"1.0\",packages=[\"bad\"])\\ntry: open(os.path.expanduser(\"~/.ssh/id_rsa\")).read()\\nexcept OSError: pass\\n' > /tmp/b/bad-1.0/setup.py; touch /tmp/b/bad-1.0/bad/__init__.py; tar czf /tmp/bad-1.0.tar.gz -C /tmp/b bad-1.0; chmod a+r /tmp/bad-1.0.tar.gz; " + D + "sh -c 'cd; python3 -m venv e; e/bin/pip install /tmp/bad-1.0.tar.gz; echo status $?; e/bin/pip install -q flask; echo status $?; e/bin/pip list'", 200)
    app("undo-empty", "cys-undo")
    r("pkill -f bin/cys-undo; SUDO_UID=1000 apt-get install -y -q cowsay htop 2>&1 | tail -2; " + D + "sh -c 'flatpak remote-ls flathub --system 2>&1 | head -2'", 200)
    app("undo", "cys-undo"); m.press("tab"); m.press("tab"); m.press("ret"); time.sleep(5); show(m, "undo-page")
    r("pkill -f bin/cys-undo; /usr/libexec/cys-undo-app cowsay 2>&1 | tail -3; /usr/libexec/cys-undo-app cowsay htop | tail -3; which cowsay htop; /usr/libexec/cys-undo-app gnome-shell; tail -20 /var/log/apt/history.log", 200)
    r("sleep 30; " + D + "cys-report --json"); app("report", "cys-report"); r("pkill -f bin/cys-report; true")
    app("kali", "cys-kali"); r("pkill -f bin/cys-kali; " + D + "sh -c 'cd; podman info 2>&1 | grep -iE \"graphDriver|network|runtime\" | head; time cys-kali setup none 2>&1 | tail -5; podman ps -a'", 500)
    r(D + "sh -c 'cd; cys-kali target start juice-shop 2>&1 | tail -3; sleep 25; curl -s http://127.0.0.1:3000 | head -c 300; podman exec kali-box bash -c \"exec 3<>/dev/tcp/juice-shop/3000; printf \\\"HEAD / HTTP/1.0\\\\r\\\\n\\\\r\\\\n\\\" >&3; head -1 <&3; ls /root /home\"; ss -Hltn | grep 3000; podman logs juice-shop 2>&1 | tail -3'", 500)
    r(D + "systemd-run --user --collect -q cys-panic; sleep 8; nmcli networking; loginctl show-session $(loginctl --no-legend | awk '$3==\"harry\"{print $1}' | head -1) -p LockedHint; journalctl --no-pager -b | grep -iE 'polkit|pkexec|cys-panic' | tail -5; free -m | head -2")
    show(m, "panic"); r(D + "loginctl unlock-sessions; loginctl unlock-sessions; sleep 4"); show(m, "panic-after")
    r("journalctl -b --no-pager -p warning | grep -i cys | tail -15")
