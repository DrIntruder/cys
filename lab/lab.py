import base64, io, shutil, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b
iso = Path(sys.argv[1]); P = b.PLATFORMS["amd64"]
def show(m, name):
    data = io.BytesIO(); m.screenshot().save(data, "JPEG", quality=75); text = base64.b64encode(data.getvalue()).decode()
    for i in range(0, len(text), 4000): print(f"IMG|{name}|{text[i:i+4000]}", flush=True)
def click(m, x, y):
    m.command_qmp("input-send-event", events=[{"type": "abs", "data": {"axis": a, "value": int(v * 32767 / s)}} for a, v, s in (("x", x, 1280), ("y", y, 800))])
    for down in (True, False):
        time.sleep(.15); m.command_qmp("input-send-event", events=[{"type": "btn", "data": {"button": "left", "down": down}}])
    time.sleep(.5)
def combo(m, *keys): m.command_qmp("send-key", keys=[{"type": "qcode", "data": k} for k in keys]); time.sleep(.5)
def typ(m, text):
    for c in text: m.press({"-": "minus", " ": "spc"}.get(c, c)); time.sleep(.06)
LIVE = b.AS_USER + "DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 USER=harry HOME=/home/harry "
with tempfile.TemporaryDirectory(dir=".") as work:
    work = Path(work).resolve(); kernel, initrd = b.extract_kernel(iso, work / "live"); serial = work / "s"
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(work / "disk"), "40G"], check=True)
    code, v = P["uefi"]; v = shutil.copy(v, work)
    fw = ["-drive", f"if=pflash,format=raw,readonly=on,file={code}", "-drive", f"if=pflash,format=raw,file={v}", "-device", "virtio-tablet-pci", "-device", "qemu-xhci",
          "-drive", f"if=none,id=hd,file={work/'disk'},format=qcow2,cache=unsafe", "-device", "virtio-blk-pci,drive=hd"]
    with b.Machine(P, [*b.disc(iso), *fw, "-kernel", str(kernel), "-initrd", str(initrd), "-append",
        "boot=live components username=harry user-fullname=harry hostname=cys timezone=Indian/Mauritius systemd.debug_shell=ttyS0",
        "-serial", f"unix:{serial},server=on,wait=off"], work) as m:
        sh = b.SerialShell(m.connect(serial)); print("ready", sh.wait_ready(200)); print(b.run_checks(sh, b.CHECKS, 90, 3)); time.sleep(8)
        print(sh.run("ls /sys/firmware/efi | head -3; ls /tmp/.X11-unix /run/user/1000 | head -40; free -m | head -3; swapon --show; systemctl --failed --no-legend")[1])
        show(m, "0-desktop")
        print(sh.run("X=$(ls /run/user/1000/.mutter-Xwaylandauth* | head -1); " + LIVE + "XAUTHORITY=$X setsid -f sh -c '/usr/libexec/cys-install > /tmp/install.log 2>&1'")); time.sleep(14)
        print(sh.run("systemctl is-active usbguard; journalctl -u usbguard --no-pager | grep -v systemd | tail -5; usbguard list-devices")[1])
        for _ in range(3): combo(m, "alt", "n"); time.sleep(1.5)
        time.sleep(4); click(m, 312, 170); time.sleep(2)
        click(m, 541, 522); typ(m, "cys-test-2026"); click(m, 770, 522); typ(m, "cys-test-2026"); time.sleep(1); show(m, "5-erase")
        combo(m, "alt", "n"); time.sleep(3); typ(m, "harry"); [m.press("tab") or time.sleep(.3) for _ in range(3)]; typ(m, "user-pass-77"); m.press("tab"); time.sleep(.3); typ(m, "user-pass-77"); time.sleep(1); show(m, "6-users")
        combo(m, "alt", "n"); time.sleep(3); show(m, "7-summary"); combo(m, "alt", "i"); time.sleep(2); show(m, "8-confirm"); combo(m, "alt", "i"); time.sleep(20); show(m, "9-installing")
        LOG = "$(ls -t /root/.cache/calamares/session.log /home/harry/.cache/calamares/session.log 2>/dev/null | head -1)"
        t = time.time()
        while time.time() - t < 700:
            done = sh.run(f"grep -cE 'finished with|All jobs|Calamares will quit|JobQueue.*finish|ViewModule.*finished|Installation failed' {LOG}; tail -1 {LOG} | cut -c1-150")[1]; print(round(time.time() - t), done.replace("\n", " | "), flush=True)
            if sh.run("pgrep -x unsquashfs; pgrep -f cys-finish; mount | grep -q calamares-root")[0] != 0 and time.time() - t > 60: break
            time.sleep(20)
        time.sleep(5); show(m, "10-finished")
        print("LOG", sh.run(f"grep -vE 'Translation|branding|QML' {LOG} | tail -150 | cut -c1-400", 60)[1])
        print("DISK", sh.run("lsblk -f; echo -n cys-test-2026 | cryptsetup open --key-file=- $(blkid -t TYPE=crypto_LUKS -o device) t; mkdir -p /mnt; mount -o subvol=@ /dev/mapper/t /mnt; mount /dev/vda2 /mnt/boot; mount /dev/vda1 /mnt/boot/efi; cat /mnt/etc/fstab /mnt/etc/crypttab; cat /mnt/boot/grub/grub.cfg | sed -n '/09_cys/,/10_linux/p'; find /mnt/boot/efi -type f; btrfs subvolume list /mnt; cat /mnt/etc/default/locale; ls /mnt/home; cryptsetup luksDump $(blkid -t TYPE=crypto_LUKS -o device) | grep -E 'Version|PBKDF'; chroot /mnt dpkg -l live-boot calamares live-config 2>&1 | tail -3; umount -R /mnt", 60)[1])
