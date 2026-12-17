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
    page = "<h1>call</h1><video autoplay id=v></video><script>navigator.mediaDevices.getUserMedia({audio:true,video:true}).then(s=>{v.srcObject=s;v.muted=true;document.title='on'}).catch(e=>document.body.append(e))</script>"
    user(f"mkdir -p /tmp/call /tmp/ff; cat > /tmp/call/index.html <<'X'\n{page}\nX\necho 'user_pref(\"media.navigator.permission.disabled\",true);' > /tmp/ff/user.js; systemd-run --user -q --collect -d --working-directory=/tmp/call python3 -m http.server 8999")
    app("firefox-call", "firefox-esr --profile /tmp/ff --no-remote http://127.0.0.1:8999/", 25)
    time.sleep(50); r("cat /home/harry/.local/state/cys/usage.json; pkill firefox; sleep 3")
    app("camera", "snapshot", 12); m.press("ret"); time.sleep(8); show(m, "camera2"); time.sleep(50)
    r("cat /home/harry/.local/state/cys/usage.json")
    user("pw-dump | python3 -c \"import json,sys\nfor i in json.load(sys.stdin):\n  f=i.get('info') or {}; p=f.get('props') or {}\n  if 'ideo' in str(p.get('media.class')) or i['type'].endswith('Link') or 'application.name' in p: print(i['id'],i['type'][-8:],f.get('state'),f.get('output-node-id'),f.get('input-node-id'),{k:p.get(k) for k in ('media.class','media.role','device.api','application.name','node.name','client.id')})\"")
    r("pkill snapshot; sleep 30"); app("report", "cys-report"); r("pkill -f bin/cys-report; true")
    user("echo 'my important notes' > ~/Documents/notes.txt; cp /usr/share/backgrounds/cys/*.* ~/Pictures/ 2>/dev/null; udisksctl mount -b /dev/sda; lsblk -f /dev/sda; gsettings list-recursively org.gnome.DejaDup | sort | head -60; deja-dup --help")
    r("ls /run/media/harry /media 2>&1; journalctl -u cys-watch -n 5 --no-pager")
    user("id=$(lsblk -no UUID /dev/sda); gsettings set org.gnome.DejaDup backend drive; gsettings set org.gnome.DejaDup.Drive uuid \"$id\"; gsettings set org.gnome.DejaDup.Drive name BACKUP; gsettings set org.gnome.DejaDup.Drive folder cys")
    app("backup1", "deja-dup --backup", 15); m.press("tab"); time.sleep(1); show(m, "backup2")
    r("ls /run/cys/alarms; find /run/media /media -maxdepth 4 | head; ps aux | grep -E 'duplicity|restic|deja' | head")
