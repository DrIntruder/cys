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
    r("dpkg -l | grep -E 'snapshot|gstreamer|libcamera|pipewire' | cut -c1-90; apt-cache depends gnome-snapshot | grep -iE 'gst|pipew|camera'")
    user("which gst-inspect-1.0 gst-device-monitor-1.0; python3 -c \"import gi; gi.require_version('Gst','1.0'); from gi.repository import Gst; Gst.init(None); m=Gst.DeviceMonitor(); m.add_filter('Video/Source',None); m.start(); import time; time.sleep(2); [print(d.get_display_name(), d.get_device_class(), d.get_properties().to_string()[:500], d.get_caps().to_string()[:300]) for d in m.get_devices()]; print(Gst.ElementFactory.find('pipewiresrc'))\"; pkill snapshot; timeout 4 env GST_DEBUG=2 RUST_LOG=debug snapshot 2>&1 | tail -30")
    user("systemd-run --user --collect -q --unit=gstcam python3 -c \"import gi; gi.require_version('Gst','1.0'); from gi.repository import Gst; import time; Gst.init(None); p=Gst.parse_launch('pipewiresrc ! fakesink'); p.set_state(Gst.State.PLAYING); time.sleep(60)\"; sleep 45")
    user("pw-dump | python3 -c \"import json,sys\nfor i in json.load(sys.stdin):\n  f=i.get('info') or {}; p=f.get('props') or {}\n  if 'ideo' in str(p.get('media.class')) or i['type'].endswith('Link') or 'application.name' in p: print(i['id'],i['type'][-8:],f.get('state'),f.get('output-node-id'),f.get('input-node-id'),{k:p.get(k) for k in ('media.class','media.role','device.api','application.name','node.name','client.id')})\"")
    r("cat /home/harry/.local/state/cys/usage.json; pkill snapshot; sleep 2")
    user("echo 'my important notes' > ~/Documents/notes.txt; cp /usr/share/backgrounds/cys/*.* ~/Pictures/ 2>/dev/null; udisksctl mount -b /dev/sda; lsblk -f /dev/sda; gsettings list-recursively org.gnome.DejaDup | sort | head -60; deja-dup --help")
    r("ls /run/media/harry /media 2>&1; journalctl -u cys-watch -n 5 --no-pager")
    user("id=$(lsblk -no UUID /dev/sda); gsettings set org.gnome.DejaDup backend drive; gsettings set org.gnome.DejaDup.Drive uuid \"$id\"; gsettings set org.gnome.DejaDup.Drive name BACKUP; gsettings set org.gnome.DejaDup.Drive folder cys")
    app("backup1", "deja-dup --backup", 12)
    for n in range(2, 5): alt(m, "f"); time.sleep(4); show(m, f"backup{n}")
    words(m, "secretwords")
    m.press("tab"); time.sleep(1); show(m, "backup5")
    r("ls /run/cys/alarms; ps aux | grep -E 'duplicity|restic|deja' | head")
