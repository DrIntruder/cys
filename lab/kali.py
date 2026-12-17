import subprocess, sys, time
from pathlib import Path
from common import *
disk = Path(os.environ["WORK"]) / "data.qcow2"; subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", disk, "60G"], check=True)
m, w = start(Path(sys.argv[1]).resolve(), ["-drive", f"file={disk},if=virtio,format=qcow2,cache=unsafe"])
with m:
    r, user, app = ready(m, w)
    r("lsblk; mkfs.ext4 -q /dev/vda && mkdir -p /home/harry/.local/share/containers && mount /dev/vda /home/harry/.local/share/containers && chown -R harry: /home/harry/.local/share; df -h | grep vda")
    r(U + "systemd-run --user --scope -q cys-kali target start webgoat 2>&1 | tail -3", 400)
    r("python3 -c \"import urllib.request as u; r=u.urlopen('http://127.0.0.1:8080/WebGoat'); print(r.status, r.url)\" 2>&1 | tail -1")
    app("webgoat", "firefox-esr --kiosk http://127.0.0.1:8080/WebGoat", 20)
