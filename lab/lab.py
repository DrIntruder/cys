import base64, io, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b
iso = Path(sys.argv[1]); platform = b.PLATFORMS["amd64"]
def show(machine, name):
    data = io.BytesIO(); machine.screenshot().save(data, "JPEG", quality=78); text = base64.b64encode(data.getvalue()).decode()
    for i in range(0, len(text), 4000): print(f"IMG|{name}|{text[i:i+4000]}", flush=True)
LIVE = b.AS_USER + "WAYLAND_DISPLAY=wayland-0 USER=harry HOME=/home/harry "
for mode in ("normal", "lab"):
  with tempfile.TemporaryDirectory() as work:
    kernel, initrd = b.extract_kernel(iso, Path(work) / "live"); serial = Path(work) / "s"
    with b.Machine(platform, [*b.disc(iso), "-kernel", str(kernel), "-initrd", str(initrd), "-append",
        "boot=live components username=harry user-fullname=harry hostname=cys timezone=Indian/Mauritius systemd.debug_shell=ttyS0 systemd.unit=multi-user.target",
        "-serial", f"unix:{serial},server=on,wait=off"], work) as m:
        sh = b.SerialShell(m.connect(serial)); print("=====", mode, sh.wait_ready(200)); time.sleep(8)
        print(sh.run("python3 -c \"import urllib.request as u; [u.urlretrieve('http://10.0.2.2:8000/'+f,'/root/'+f) for f in ('guest.sh','files.tar','hook')]\" && bash /root/guest.sh", 400)[1])
        if mode == "lab":
            print(sh.run("systemctl stop NetworkManager ufw apparmor unattended-upgrades; aa-teardown; ip addr flush dev $(ip -o link | awk -F': ' '!/lo:/{print $2; exit}'); sed 's/^boot/cys.viruslab boot/' /proc/cmdline >/dev/null; /usr/libexec/cys-virus-lab-setup; echo setup $?; systemctl start cys-fake-dns; ls /run/cys; cat /etc/resolv.conf")[1])
        else: print(sh.run("systemctl start ufw; systemctl is-active ufw apparmor; systemctl cat apparmor | grep -i condition; /usr/libexec/cys-virus-lab-setup; rm -rf /run/cys")[1])
        sh.run("systemctl isolate graphical.target", 60); b.run_checks(sh, b.CHECKS[:1], 120); time.sleep(14)
        if mode == "normal":
            print(b.run_checks(sh, b.CHECKS[1:], 20)); sh.run(LIVE + "setsid -f cys-center"); time.sleep(9); show(m, "1-center"); [m.press("tab") or time.sleep(.3) for _ in range(6)]; m.press("ret"); time.sleep(3); show(m, "1b-hacked")
            print(sh.run(LIVE + "timeout 5 cys-center 2>&1 | tail -5; cys-center --json")[1])
            sh.run("cd /home/harry; " + LIVE + "setsid -f gnome-terminal"); time.sleep(8)
            for c in "curl spc x dot sh spc shift+backslash spc bash".split():
                if "+" in c: m.command_qmp("send-key", keys=[{"type":"qcode","data":k} for k in c.split("+")])
                elif len(c) > 1 and c in ("curl","sh","bash"): [m.press(k) or time.sleep(.1) for k in c]
                else: m.press(c)
                time.sleep(.15)
            m.press("ret"); time.sleep(3); show(m, "2-scam")
        else:
            show(m, "3-lab-desktop"); print(b.run_checks(sh, b.LAB_CHECKS, 20))
            print(sh.run("cat /tmp/report")[1]); sh.run(LIVE + "setsid -f cys-virus-lab"); time.sleep(8); show(m, "4-lab")
            [m.press("tab") or time.sleep(.3) for _ in range(3)]; m.press("ret"); time.sleep(14); show(m, "5-report")
            print(sh.run(LIVE + "timeout 5 cys-virus-lab 2>&1 | tail -5")[1])
