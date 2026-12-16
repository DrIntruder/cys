import sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b
iso = Path(sys.argv[1]); P = b.PLATFORMS["amd64"]
with tempfile.TemporaryDirectory() as work:
    kernel, initrd = b.extract_kernel(iso, Path(work) / "live"); serial = Path(work) / "s"
    with b.Machine(P, [*b.disc(iso), "-kernel", str(kernel), "-initrd", str(initrd), "-append",
        "boot=live components username=harry hostname=cys systemd.debug_shell=ttyS0 systemd.unit=multi-user.target",
        "-serial", f"unix:{serial},server=on,wait=off"], work) as m:
        sh = b.SerialShell(m.connect(serial)); print("ready", sh.wait_ready(200)); time.sleep(8)
        sh.run("export DEBIAN_FRONTEND=noninteractive; apt-get update -qq")
        print(sh.run("apt-get install -y -qq --no-install-recommends calamares calamares-settings-debian 2>&1 | tail -3", 400)[1])
        print(sh.run("apt-cache policy calamares timeshift snapper usbguard usbguard-notifier keepassxc-full keepassxc webext-ublock-origin-firefox deja-dup firmware-iwlwifi firmware-realtek firmware-atheros firmware-linux-nonfree firmware-misc-nonfree isenkram grub-btrfs btrfs-progs cryptsetup-initramfs shim-signed grub-efi-amd64-signed squashfs-tools libarchive-tools | grep -E '^[a-z]|Candidate'")[1])
        print(sh.run("dpkg -L calamares-settings-debian | grep -vE '\\.(qm|png|svg)$'; ls /etc/calamares /etc/calamares/modules /usr/share/calamares/modules /usr/lib/*/calamares/modules 2>&1")[1])
        print(sh.run("for f in /etc/calamares/settings.conf /etc/calamares/modules/*.conf; do echo \"=== $f\"; grep -vE '^ *#|^$' $f; done")[1])
        print("SCRIPTS", sh.run("for f in /usr/sbin/*bootloader-config /usr/sbin/*sources* /usr/lib/calamares/modules/*/*.sh /usr/lib/*/calamares/modules/{bootloader-config,sources-media,sources-final,automirror,dpkg-unsafe-io}*/*; do [ -f $f ] && echo \"=== $f\" && cat $f; done")[1])
        print("PARTCONF", sh.run("cat /usr/share/calamares/modules/partition.conf", 30)[1])
        print("MOUNT", sh.run("grep -vE '^ *#|^$' /usr/share/calamares/modules/mount.conf /usr/share/calamares/modules/luksbootkeyfile.conf /usr/share/calamares/modules/fstab.conf /usr/share/calamares/modules/initramfscfg.conf 2>/dev/null")[1])
