import subprocess, sys, time
from pathlib import Path
from common import *
disk = Path(os.environ["WORK"]) / "data.qcow2"; subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", disk, "60G"], check=True)
m, w = start(Path(sys.argv[1]).resolve(), ["-drive", f"file={disk},if=virtio,format=qcow2,cache=unsafe"])
with m:
    r, user, app = ready(m, w)
    r("lsblk; mkfs.ext4 -q /dev/vda && mkdir -p /home/harry/.local/share/containers && mount /dev/vda /home/harry/.local/share/containers && chown -R harry: /home/harry/.local/share; df -h | grep vda")
    user("cys-kali setup none 2>&1 | tail -2; podman exec -e DEBIAN_FRONTEND=noninteractive kali-box sh -c 'apt-get update -qq; apt-get install -y -qq --no-install-recommends wireshark' | tail -2", 900)
    user("podman exec kali-box sh -c 'timeout 25 wireshark 2>&1 | tail -20' & sleep 20; wait", 60); show(m, "wireshark0")
    user("podman exec -d kali-box sh -c 'wireshark > /tmp/w.log 2>&1'; sleep 25; podman exec kali-box sh -c 'cat /tmp/w.log; pgrep -a wireshark; env | grep -i DISPLAY; dpkg -l | grep -i qt6 | cut -c1-70'", 60); show(m, "wireshark")
    r(U + "systemd-run --user --scope -q cys-kali target start webgoat 2>&1 | tail -3", 400)
    r("python3 -c \"import urllib.request as u; r=u.urlopen('http://127.0.0.1:8080/WebGoat'); print(r.status, r.url)\" 2>&1 | tail -1")
    app("webgoat", "firefox-esr --kiosk http://127.0.0.1:8080/WebGoat", 20)
