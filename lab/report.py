import subprocess, sys, time
from pathlib import Path
from common import *
work = Path(os.environ["WORK"]); stick = work / "stick.img"
subprocess.run(["truncate", "-s", "3G", stick], check=True); subprocess.run(["mkfs.ext4", "-q", "-L", "BACKUP", "-E", "root_owner=1000:1000", stick], check=True)
m, w = start(Path(sys.argv[1]).resolve(), ["-audiodev", "none,id=a", "-device", "intel-hda", "-device", "hda-duplex,audiodev=a",
    "-drive", f"if=none,id=st,file={stick},format=raw", "-device", "qemu-xhci,id=x", "-device", "usb-storage,bus=x.0,drive=st,removable=on"], "6000")
with m:
    r, user, app = ready(m, w)
    r("modprobe vivid n_devs=1 node_types=0x1; ls /dev/video*; usbguard list-devices; lsblk -o NAME,LABEL,TRAN,MOUNTPOINT")
    r("systemctl --user --machine=harry@ restart cys-usage; ls ~harry/.ssh ~harry/.aws ~harry/Documents -A")
    app("camera", "snapshot", 12); m.press("tab"); m.press("ret"); time.sleep(10); show(m, "camera2"); time.sleep(40)
    user("pw-dump | python3 -c \"import json,sys\nfor i in json.load(sys.stdin):\n  f=i.get('info') or {}; p=f.get('props') or {}\n  if 'ideo' in str(p.get('media.class')) or i['type'].endswith('Link') or 'application.name' in p: print(i['id'],i['type'][-8:],f.get('state'),f.get('output-node-id'),f.get('input-node-id'),{k:p.get(k) for k in ('media.class','media.role','device.api','application.name','node.name','client.id')})\"")
    r("cat /home/harry/.local/state/cys/usage.json; pkill snapshot; sleep 2")
    user("echo 'my important notes' > ~/Documents/notes.txt; cp /usr/share/backgrounds/cys/*.* ~/Pictures/ 2>/dev/null; udisksctl mount -b /dev/sda; lsblk -f /dev/sda; gsettings list-recursively org.gnome.DejaDup | sort | head -60; deja-dup --help")
    r("ls /run/media/harry /media 2>&1; journalctl -u cys-watch -n 5 --no-pager")
    user("id=$(lsblk -no UUID /dev/sda); gsettings set org.gnome.DejaDup backend drive; gsettings set org.gnome.DejaDup.Drive uuid \"$id\"; gsettings set org.gnome.DejaDup.Drive name BACKUP; gsettings set org.gnome.DejaDup.Drive folder cys")
    app("backup1", "deja-dup --backup", 12)
    def keys(*names):
        for n in names: m.press(n); time.sleep(.5)
    alt(m, "f"); time.sleep(3); alt(m, "f"); time.sleep(1); keys("tab", "tab", "tab", "ret"); time.sleep(8); show(m, "backup2")
    words(m, "secretwords"); time.sleep(1); show(m, "backup3"); keys("tab"); words(m, "secretwords"); time.sleep(1); show(m, "backup4")
    alt(m, "f"); time.sleep(6); show(m, "backup5"); time.sleep(40); show(m, "backup6")
    r("ls /run/cys/alarms; ls -la /media/harry/BACKUP/*; ps aux | grep -E 'duplicity|restic|deja' | head; journalctl --user-unit '*' -n 20 --no-pager | cut -c1-200")
