import subprocess, sys, time
from pathlib import Path
from common import *
disk = Path(os.environ["WORK"]) / "data.qcow2"; subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", disk, "60G"], check=True)
m, w = start(Path(sys.argv[1]).resolve(), ["-drive", f"file={disk},if=virtio,format=qcow2,cache=unsafe"])
with m:
    r, user, app = ready(m, w)
    r("lsblk; mkfs.ext4 -q /dev/vda && mkdir -p /home/harry/.local/share/containers && mount /dev/vda /home/harry/.local/share/containers && chown -R harry: /home/harry/.local/share; df -h | grep vda")
    r("systemctl --user --machine=harry@ show-environment | grep -E 'DISPLAY|XAUTH'")
    user("cys-kali setup small 2>&1 | tail -5", 900)
    user("for t in nmap nc curl whatweb nikto gobuster sqlmap hydra john; do podman exec kali-box which $t || echo MISSING $t; done; podman exec kali-box ls -la /usr/share/wordlists; podman exec kali-box nmap --version | head -1; podman exec kali-box sqlmap --version; podman exec kali-box hydra -h | head -1; podman exec kali-box john --list=build-info | head -1", 90)
    user("cys-kali target start webgoat 2>&1 | tail -3; podman ps -a", 600)
    r("for i in $(seq 1 30); do python3 -c \"import urllib.request as u; r=u.urlopen('http://127.0.0.1:8080/WebGoat'); print(r.status, r.url)\" 2>/dev/null && break; sleep 5; done", 200)
    user("podman exec kali-box curl -sIL http://webgoat:8080/WebGoat | grep -E '^HTTP|^Loc'; podman exec kali-box whatweb -q http://webgoat:8080/WebGoat --log-brief=/dev/stdout; podman logs webgoat 2>&1 | tail -4")
    app("webgoat", "firefox-esr --kiosk http://127.0.0.1:8080/WebGoat", 20); r("pkill firefox; sleep 2")
    user("cys-kali setup top10 2>&1 | tail -8", 1700)
    r("df -h | grep vda; free -m | head -2")
    user("for t in msfconsole burpsuite wireshark aircrack-ng hydra john netexec nmap responder sqlmap; do podman exec kali-box which $t || echo MISSING $t; done; podman exec kali-box msfconsole -q -x 'version; exit' 2>&1 | tail -3", 200)
    user("podman exec -d kali-box wireshark; sleep 12; podman exec kali-box sh -c 'ls -la /run/cys-screen; pgrep -a wireshark'"); show(m, "wireshark")
    user("podman exec kali-box sh -c 'pkill wireshark; java -version 2>&1 | head -1'; podman exec -d kali-box sh -c 'burpsuite > /root/burp.log 2>&1'; sleep 45; podman exec kali-box tail -5 /root/burp.log", 90); show(m, "burp")
    app("kali-window", "cys-kali", 8)
