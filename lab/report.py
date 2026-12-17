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
    user("echo 'my important notes' > ~/Documents/notes.txt; cp /usr/share/backgrounds/cys/*.* ~/Pictures/ 2>/dev/null; udisksctl mount -b /dev/sda; lsblk -f /dev/sda; gsettings list-recursively org.gnome.DejaDup | sort | head -60; deja-dup --help")
    r("ls /run/media/harry /media 2>&1; journalctl -u cys-watch -n 5 --no-pager")
    user("id=$(lsblk -no UUID /dev/sda); gsettings set org.gnome.DejaDup backend drive; gsettings set org.gnome.DejaDup.Drive uuid \"$id\"; gsettings set org.gnome.DejaDup.Drive name BACKUP; gsettings set org.gnome.DejaDup.Drive folder cys")
    app("backup1", "deja-dup --backup", 12)
    def keys(*names):
        for n in names: m.press(n); time.sleep(.5)
    alt(m, "f"); time.sleep(3); alt(m, "f"); time.sleep(1); keys("tab", "tab", "tab", "ret"); time.sleep(8); show(m, "backup2")
    words(m, "secretwords"); time.sleep(1); show(m, "backup3"); keys("tab", "tab"); words(m, "secretwords"); time.sleep(1); show(m, "backup4")
    alt(m, "f"); time.sleep(6); show(m, "backup5"); time.sleep(40); show(m, "backup6")
    r("ls /run/cys/alarms; ls -la /media/harry/BACKUP/*; ps aux | grep -E 'duplicity|restic|deja' | head; journalctl --user-unit '*' -n 20 --no-pager | cut -c1-200")
    r("sleep 30; du -sh /media/harry/BACKUP/cys; ls /run/cys/alarms; grep -rl 'my important' /media/harry/BACKUP; pkill deja-dup; rm /home/harry/Documents/notes.txt; sleep 2", 90)
    user("gsettings get org.gnome.DejaDup last-backup; python3 -c \"import sys; sys.path.insert(0,'/usr/lib/cys'); from cys import status; print(status.backup())\"")
    app("restore1", "deja-dup --restore /home/harry/Documents/notes.txt", 12); alt(m, "f"); time.sleep(8); show(m, "restore2"); words(m, "secretwords"); keys("ret"); time.sleep(12); show(m, "restore3")
    alt(m, "r"); time.sleep(6); show(m, "restore4"); words(m, "secretwords"); keys("ret"); time.sleep(15); show(m, "restore5")
    r("cat /home/harry/Documents/notes.txt; ls /run/cys/alarms; pkill deja-dup; sleep 2")
    app("restore8", "deja-dup", 8)
