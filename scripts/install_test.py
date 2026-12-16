#!/usr/bin/env python3
"""Install Cys on an empty virtual disk as a person would, and check the result.

1. Goes through the installer with the mouse and keyboard, with encryption on.
2. Starts the installed system with Secure Boot, signs in and checks it.
3. Damages the system and goes back to before the damage from the start-up menu.

Usage: install_test.py ISO [--output DIR]
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from boot_test import AS_USER, PLATFORMS, USER, Machine, SerialShell, disc, extract_kernel, run_checks

PASSPHRASE, PASSWORD = "cys-test-2026", "user-pass-77"
SCREEN = (1280, 800)
DESKTOP = AS_USER + f"DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 USER={USER} HOME=/home/{USER} "
CYS = "python3 -c 'import sys; sys.path.insert(0, \"/usr/lib/cys\"); from cys import snapshots, status; {}'"
NOTE = f"/home/{USER}/Documents/note.txt"

INSTALLED = [
    ("the person is signed in", f"pgrep -u {USER} -x gnome-shell"),
    ("the disk is encrypted with LUKS2", "cryptsetup status $(findmnt -no SOURCE / | cut -d[ -f1) | grep LUKS2"),
    ("Secure Boot is on", "mokutil --sb-state | grep enabled"),
    ("AppArmor is on", "systemctl is-active apparmor && aa-status --enabled"),
    ("the firewall is on", "ufw status | grep -w active"),
    ("security updates are on", "systemctl is-active apt-daily-upgrade.timer && "
     "unattended-upgrade --dry-run --debug 2>&1 | grep 'Debian-Security'"),
    ("the installer and live system are gone", "! command -v calamares && ! dpkg -s live-boot 2>/dev/null | grep -w installed"),
    ("nobody is administrator without a password", f"! runuser -u {USER} -- sudo -n true"),
    ("nothing failed to start", "! systemctl --failed --no-legend --plain | grep ."),
]
PROTECTED = [
    ("an earlier version of a file comes back",
     f"runuser -u {USER} -- sh -c 'echo first > {NOTE}' && /usr/libexec/cys-snapshots home && "
     f"runuser -u {USER} -- sh -c 'echo ruined > {NOTE}' && runuser -u {USER} -- "
     + CYS.format(f'found = snapshots.versions("{NOTE}"); snapshots.restore(found[0][1], "{NOTE}")')
     + f" && grep -x first {NOTE}"),
    ("the person's programs cannot delete earlier versions",
     f"! runuser -u {USER} -- sh -c 'rm -rf /.snapshots/home/*' && ls -d /.snapshots/home/*/{USER}/Documents/note.txt"),
    ("a recovery key opens the disk",
     f"key=$(echo {PASSPHRASE} | /usr/libexec/cys-recovery-key) && disk=$(blkid -t TYPE=crypto_LUKS -o device) && "
     "printf %s \"$key\" | cryptsetup open --test-passphrase --key-file=- $disk && "
     "! printf wrong | cryptsetup open --test-passphrase --key-file=- $disk"),
    ("a wrong passphrase makes no recovery key", "! echo nope | /usr/libexec/cys-recovery-key"),
    ("Cys Center only asks for a backup",
     f"{DESKTOP} cys-center --json > /tmp/center; cat /tmp/center; [ $(grep -c '\"problem\"' /tmp/center) = 1 ] && "
     "grep -q 'Back up to a USB drive' /tmp/center"),
]


class Computer(Machine):
    """A machine with a disk, a mouse and UEFI."""

    def __init__(self, arguments, workdir, disk, variables, secure=False):
        platform = dict(PLATFORMS["amd64"])
        code = "/usr/share/OVMF/OVMF_CODE_4M.fd"
        extra = []
        if secure:
            code = "/usr/share/OVMF/OVMF_CODE_4M.ms.fd"
            platform["qemu"] = [part.replace("q35", "q35,smm=on") for part in platform["qemu"]]
            extra = ["-global", "driver=cfi.pflash01,property=secure,value=on"]
        self.serial = Path(workdir) / "serial.sock"
        super().__init__(platform, [
            *extra, "-drive", f"if=pflash,format=raw,readonly=on,file={code}",
            "-drive", f"if=pflash,format=raw,file={variables}", "-device", "virtio-tablet-pci", "-device", "qemu-xhci",
            "-drive", f"if=none,id=disk,file={disk},format=qcow2,cache=unsafe",
            "-device", "virtio-blk-pci,drive=disk", "-serial", f"unix:{self.serial},server=on,wait=off",
            *arguments], workdir)

    def click(self, x, y):
        self.command_qmp("input-send-event", events=[
            {"type": "abs", "data": {"axis": axis, "value": value * 32767 // size}}
            for axis, value, size in (("x", x, SCREEN[0]), ("y", y, SCREEN[1]))])
        for down in (True, False):
            time.sleep(.15)
            self.command_qmp("input-send-event",
                             events=[{"type": "btn", "data": {"button": "left", "down": down}}])
        time.sleep(.5)

    def combo(self, *keys):
        self.command_qmp("send-key", keys=[{"type": "qcode", "data": key} for key in keys])
        time.sleep(.5)

    def write(self, text):
        for letter in text:
            self.press("minus" if letter == "-" else letter)
            time.sleep(.07)


def install(iso, work, disk, variables, output, timeout):
    """Return a problem, or None once Cys is installed."""
    kernel, initrd = extract_kernel(iso, work / "live")
    options = f"boot=live components username={USER} user-fullname={USER} hostname=cys timezone=Indian/Mauritius"
    with Computer([*disc(iso), "-kernel", str(kernel), "-initrd", str(initrd), "-append",
                   f"{options} systemd.debug_shell=ttyS0"], work, disk, variables) as machine:
        shell = SerialShell(machine.connect(machine.serial))
        if not shell.wait_ready(timeout) or run_checks(shell, INSTALLED[:1], timeout):
            return "the live system did not start"
        time.sleep(15)

        def page(name):
            time.sleep(3)
            machine.screenshot().save(output / f"install-{name}.png")
        shell.run(f"X=$(ls /run/user/1000/.mutter-Xwaylandauth* | head -1); {DESKTOP} XAUTHORITY=$X "
                  "setsid -f sh -c '/usr/libexec/cys-install > /tmp/install.log 2>&1'")
        time.sleep(12)
        page("1-welcome")
        machine.combo("alt", "n")
        page("2-place")
        machine.combo("alt", "n")
        page("3-keyboard")
        machine.combo("alt", "n")
        time.sleep(3)
        machine.click(312, 172)  # erase disk
        time.sleep(1)
        for field in (541, 770):
            machine.click(field, 522)
            machine.write(PASSPHRASE)
        page("4-disk")
        machine.combo("alt", "n")
        time.sleep(2)
        machine.write(USER)
        for _ in range(3):
            machine.press("tab")
            time.sleep(.3)
        machine.write(PASSWORD)
        machine.press("tab")
        time.sleep(.3)
        machine.write(PASSWORD)
        page("5-person")
        machine.combo("alt", "n")
        page("6-summary")
        machine.combo("alt", "i")
        time.sleep(2)
        machine.combo("alt", "i")
        log, deadline = "/root/.cache/calamares/session.log", time.monotonic() + timeout * 3
        while time.monotonic() < deadline:
            time.sleep(10)
            if shell.run(f"grep -E 'completion: (succeeded|failed)|Installation failed' {log}")[0] == 0:
                break
        page("7-finished")
        (output / "installer.log").write_text(shell.run(f"tail -n 400 {log}", 60)[1] + "\n")
        if shell.run(f"grep 'completion: succeeded' {log}")[0] != 0:
            return "the installer did not finish"

        # Only for this test: a root shell on the serial port of the installed system.
        status, details = shell.run(
            "set -x; mkdir -p /target && mount -o subvol=@ /dev/mapper/luks-* /target && mount /dev/vda2 /target/boot && "
            "mount /dev/vda1 /target/boot/efi && echo 'GRUB_CMDLINE_LINUX_DEFAULT=\"quiet splash systemd.debug_shell=ttyS0\"' "
            "> /target/etc/default/grub.d/zz-test.cfg && sed -i 's/quiet splash/quiet splash systemd.debug_shell=ttyS0/' "
            "/target/boot/grub/grub.cfg; echo $?; cat /target/etc/fstab /target/etc/crypttab /target/etc/default/locale; "
            "find /target/boot/efi -type f; sed -n '/09_cys ###/,/END.*09_cys/p' /target/boot/grub/grub.cfg; "
            "umount -R /target && sync", 60)
        (output / "installed-files.log").write_text(details + "\n")
        return None if status == 0 else "the installed disk could not be opened"


def unlock(machine, shell, output, name, timeout):
    """Type the disk passphrase until the system carries on."""
    deadline = time.monotonic() + timeout
    time.sleep(15)
    machine.screenshot().save(output / f"{name}-passphrase.png")
    while time.monotonic() < deadline:
        machine.write(PASSPHRASE)
        machine.press("ret")
        if shell.wait_ready(40):
            return True
    return False


def sign_in(machine, shell, timeout):
    run_checks(shell, [("the sign-in screen appeared", "pgrep -u Debian-gdm gnome-shell")], timeout)
    time.sleep(10)
    machine.press("ret")
    time.sleep(3)
    machine.write(PASSWORD)
    machine.press("ret")
    time.sleep(15)


def check_installed(work, disk, variables, output, timeout):
    problems = []

    def check(shell, checks, seconds):
        for name, details in run_checks(shell, checks, seconds):
            print(f"  FAILED  {name}\n{details}", flush=True)
            problems.append(name)

    with Computer([], work, disk, variables, secure=True) as machine:
        shell = SerialShell(machine.connect(machine.serial))
        try:
            print("Starting the installed system:", flush=True)
            if not unlock(machine, shell, output, "start", timeout):
                return ["the installed system did not start"]
            print("  ok      the passphrase opened the disk", flush=True)
            sign_in(machine, shell, timeout)
            check(shell, INSTALLED, 120)
            machine.screenshot().save(output / "installed-desktop.png")
            print("Protection:", flush=True)
            check(shell, PROTECTED, 0)
            check_usb_lock(machine, shell, problems)

            print("Going back after a bad update:", flush=True)
            shell.run("touch /etc/this-is-the-broken-one; mv /usr/lib/systemd/systemd /usr/lib/systemd/gone; sync", 60)
            machine.command_qmp("system_reset")
            time.sleep(4)
            for _ in range(40):  # hold the menu before it starts by itself
                machine.press("down")
                time.sleep(.2)
                if machine.screenshot().getcolors(60) is None:
                    break
            time.sleep(.5)
            machine.press("home")
            time.sleep(.5)
            machine.press("down")
            time.sleep(.5)
            machine.screenshot().save(output / "menu.png")
            machine.press("ret")
            time.sleep(1)
            machine.screenshot().save(output / "menu-go-back.png")
            machine.press("ret")
            if not unlock(machine, shell, output, "go-back", timeout):
                return problems + ["going back did not repair the system"]
            check(shell, [
                ("the system went back", "test -s /var/lib/cys/went-back-to && ! test -e /etc/this-is-the-broken-one"),
                ("personal files stayed as they were", f"grep -x first {NOTE}")], 30)
        finally:
            machine.screenshot().save(output / "installed-last.png")
    return problems


def check_usb_lock(machine, shell, problems):
    """Plug in a keyboard while the screen is locked, then another while it is not."""
    def blocked():
        return shell.run("usbguard list-devices --blocked | grep -c QEMU")[1].strip()
    shell.run("loginctl lock-sessions")
    time.sleep(6)
    machine.command_qmp("device_add", driver="usb-kbd", id="stranger")
    time.sleep(4)
    locked = blocked()
    shell.run("loginctl unlock-sessions")
    time.sleep(6)
    machine.command_qmp("device_add", driver="usb-mouse", id="friend")
    time.sleep(4)
    unlocked = shell.run("usbguard list-devices --allowed | grep -c 'USB Mouse'")[1].strip()
    if locked == "1" and unlocked == "1":
        print("  ok      new USB devices are refused only while locked", flush=True)
    else:
        print(f"  FAILED  USB lock: {locked} refused while locked, {unlocked} allowed after\n"
              + shell.run("usbguard list-devices; journalctl -b --no-pager | grep -iE 'usb-prot|usbguard' | tail -n 15")[1])
        problems.append("the USB lock does not work")


def main():
    parser = argparse.ArgumentParser(description="Install Cys in QEMU and check the installed system.")
    parser.add_argument("iso", type=Path)
    parser.add_argument("--output", type=Path, default=Path("install-test"))
    parser.add_argument("--timeout", type=int, default=240, help="seconds allowed for each stage")
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=".") as folder:
        work = Path(folder).resolve()
        disk = work / "disk.qcow2"
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(disk), "40G"], check=True)
        first = shutil.copy("/usr/share/OVMF/OVMF_VARS_4M.fd", work / "first.fd")
        print("Installing:", flush=True)
        problem = install(options.iso.resolve(), work, disk, first, options.output, options.timeout)
        if problem:
            problems = [problem]
        else:
            print("  ok      the installer finished", flush=True)
            # Fresh firmware settings: the disk must start on a computer that has never seen it.
            secure = shutil.copy("/usr/share/OVMF/OVMF_VARS_4M.ms.fd", work / "secure.fd")
            problems = check_installed(work, disk, secure, options.output, options.timeout)
    print("\nNot ready: " + "; ".join(problems) if problems else "\nAll checks passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
