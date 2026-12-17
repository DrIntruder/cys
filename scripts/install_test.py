#!/usr/bin/env python3
"""Install Cys on an empty virtual disk as a person would, and check the result.

1. Goes through the installer with the mouse and keyboard, with encryption on.
2. Starts the installed system with Secure Boot, signs in and checks it.
3. Damages the system and goes back to before the damage from the start-up menu.

Usage: install_test.py ISO [--architecture amd64|arm64] [--slow TIMES] [--output DIR]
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
slow = 1  # how many times slower than a normal computer this one is
DESKTOP = AS_USER + f"DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 USER={USER} HOME=/home/{USER} "
CYS = "python3 -c 'import sys; sys.path.insert(0, \"/usr/lib/cys\"); from cys import snapshots, status; {}'"
NOTE = f"/home/{USER}/Documents/note.txt"

MENU_COLOUR = (7, 10, 32)  # the background of the Cys start-up menu
SECURE_BOOT = [("Secure Boot is on", "mokutil --sb-state | grep enabled")]
INSTALLED = [
    ("the person is signed in", f"pgrep -u {USER} -x gnome-shell"),
    ("the disk is encrypted with LUKS2", "cryptsetup status $(findmnt -no SOURCE / | cut -d[ -f1) | grep LUKS2"),
    ("AppArmor is on", "systemctl is-active apparmor && aa-status --enabled"),
    ("the firewall is on", "ufw status | grep -w active"),
    ("security updates are on", "systemctl is-active apt-daily-upgrade.timer && "
     "unattended-upgrade --dry-run --debug 2>&1 | grep 'Debian-Security'"),
    ("the installer and live system are gone", "! command -v calamares && ! dpkg -s live-boot 2>/dev/null | grep -w installed"),
    ("nobody is administrator without a password", f"! runuser -u {USER} -- sudo -n true"),
    ("dates are in the chosen language", "cat /etc/default/locale; ! grep -v en_US /etc/default/locale && grep LANG=en_US /etc/default/locale"),
    ("the sign-in screen has the Cys logo",
     "grep -x \"logo='/usr/share/plymouth/themes/cys/watermark.png'\" /etc/gdm3/greeter.dconf-defaults"),
    ("the start-up screen is Cys's own",
     "mkdir -p /tmp/start && unmkinitramfs /boot/initrd.img-$(uname -r) /tmp/start && "
     "cmp $(find /tmp/start -path '*themes/cys/watermark.png') /usr/share/plymouth/themes/cys/watermark.png && "
     "grep -rq 'Type your disk passphrase' /tmp/start --include=functions; result=$?; rm -rf /tmp/start; [ $result = 0 ]"),
    ("nothing failed to start", "! systemctl --failed --no-legend --plain | grep ."),
]
NEW_TOOLS = [
    ("an app and what it brought can be undone",
     "SUDO_UID=1000 apt-get install -y -q cowsay > /dev/null 2>&1; test -e /usr/games/cowsay && /usr/libexec/cys-undo-app cowsay > /tmp/undo 2>&1; "
     "tail -n 4 /tmp/undo; ! test -e /usr/games/cowsay && ! /usr/libexec/cys-undo-app gnome-shell"),
    ("Kali Box reaches a practice target, and only this computer does",
     f"{DESKTOP} sh -c 'cd; cys-kali setup none && cys-kali target start juice-shop' > /tmp/kali 2>&1; tail -n 5 /tmp/kali; "
     f"for i in $(seq 30); do {DESKTOP} podman exec kali-box bash -c 'exec 3<>/dev/tcp/juice-shop/3000; printf \"HEAD / HTTP/1.0\\r\\n\\r\\n\" >&3; head -n 1 <&3' "
     "2>/dev/null | grep 200 && break; sleep 3; done && ss -Hltn | grep '127.0.0.1:3000' && "
     f"! {DESKTOP} podman exec kali-box ls /home/{USER}/Documents && {DESKTOP} podman exec kali-box grep -i kali /etc/os-release"),
    ("the panic key goes offline, locks and keeps the files",
     f"{AS_USER} systemd-run --user --collect -q cys-panic; for i in $(seq 20); do sleep 2; [ -e /.snapshots/keep-everything ] && break; done; "
     f"nmcli networking; nmcli networking | grep disabled && [ -e /.snapshots/keep-everything ] && "
     f"{AS_USER} gdbus call --session --dest org.gnome.ScreenSaver --object-path /org/gnome/ScreenSaver --method org.gnome.ScreenSaver.GetActive | grep true; "
     "result=$?; nmcli networking on; loginctl unlock-sessions; /usr/libexec/cys-snapshots release; [ $result = 0 ]"),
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


def pause(seconds):
    time.sleep(seconds * slow)


class Computer(Machine):
    """A machine with a disk, a mouse and UEFI."""

    def __init__(self, architecture, arguments, workdir, disk, variables, secure=False):
        platform = dict(PLATFORMS[architecture])
        code, extra = platform["uefi"][0], []
        if secure:
            code = "/usr/share/OVMF/OVMF_CODE_4M.ms.fd"
            platform["qemu"] = [part.replace("q35", "q35,smm=on") for part in platform["qemu"]]
            extra = ["-global", "driver=cfi.pflash01,property=secure,value=on"]
        if architecture == "amd64":  # the ARM machine has these already
            extra += ["-device", "virtio-tablet-pci", "-device", "qemu-xhci"]
        self.serial = Path(workdir) / "serial.sock"
        self.serial.unlink(missing_ok=True)
        super().__init__(platform, [
            *extra, "-drive", f"if=pflash,format=raw,readonly=on,file={code}",
            "-drive", f"if=pflash,format=raw,file={variables}",
            "-drive", f"if=none,id=disk,file={disk},format=qcow2,cache=unsafe",
            "-device", "virtio-blk-pci,drive=disk", "-serial", f"unix:{self.serial},server=on,wait=off",
            *arguments], workdir)

    def click(self, x, y):
        self.command_qmp("input-send-event", events=[
            {"type": "abs", "data": {"axis": axis, "value": value * 32767 // size}}
            for axis, value, size in (("x", x, SCREEN[0]), ("y", y, SCREEN[1]))])
        for down in (True, False):
            pause(.15)
            self.command_qmp("input-send-event",
                             events=[{"type": "btn", "data": {"button": "left", "down": down}}])
        pause(.5)

    def combo(self, *keys):
        self.command_qmp("send-key", keys=[{"type": "qcode", "data": key} for key in keys])
        pause(.5)

    def write(self, text):
        for letter in text:
            self.press("minus" if letter == "-" else letter)
            pause(.07)


def install(architecture, iso, work, disk, variables, output, timeout):
    """Return a problem, or None once Cys is installed."""
    kernel, initrd = extract_kernel(iso, work / "live")
    options = f"boot=live components username={USER} user-fullname={USER} hostname=cys timezone=Indian/Mauritius"
    with Computer(architecture, [*disc(iso), "-kernel", str(kernel), "-initrd", str(initrd), "-append",
                   f"{options} console=tty0 systemd.debug_shell={PLATFORMS[architecture]['serial']}"], work, disk, variables) as machine:
        shell = SerialShell(machine.connect(machine.serial), architecture == "arm64")
        if not shell.wait_ready(timeout) or run_checks(shell, INSTALLED[:1], timeout):
            return "the live system did not start"
        pause(15)

        def page(name):
            pause(3)
            machine.screenshot().save(output / f"install-{name}.png")
        log = "/root/.cache/calamares/session.log"

        def said(words, seconds):
            """Wait for the installer's own log, because an emulated Mac can be very slow."""
            return shell.run(f"(for i in $(seq {seconds}); do grep -q '{words}' {log} && exit 0; sleep 1; done; exit 1)", seconds + 30)[0] == 0

        # A slow machine's screen can go to sleep before the installer opens.
        shell.run(f"{DESKTOP} gsettings set org.gnome.desktop.session idle-delay 0")
        machine.press("esc")
        shell.run(f"X=$(ls /run/user/1000/.mutter-Xwaylandauth* | head -1); {DESKTOP} XAUTHORITY=$X "
                  "setsid -f sh -c '/usr/libexec/cys-install > /tmp/install.log 2>&1'")
        said("All requirements have been checked", 300)
        pause(12)
        page("1-welcome")
        machine.combo("alt", "n")
        page("2-place")
        machine.combo("alt", "n")
        page("3-keyboard")
        machine.combo("alt", "n")
        for _ in range(8):
            pause(3)
            machine.click(316, 177)  # erase disk
            if said('InstallChoice Config::[^N]', 5):
                break
        pause(1)
        for field in (555, 780):
            machine.click(field, 498)
            machine.write(PASSPHRASE)
        page("4-disk")
        machine.combo("alt", "n")
        pause(2)
        machine.write(USER)
        for _ in range(3):
            machine.press("tab")
            pause(.3)
        machine.write(PASSWORD)
        machine.press("tab")
        pause(.3)
        machine.write(PASSWORD)
        page("5-person")
        machine.combo("alt", "n")
        page("6-summary")
        machine.combo("alt", "i")
        pause(2)
        machine.combo("alt", "i")
        deadline = time.monotonic() + timeout * 3
        while time.monotonic() < deadline:
            pause(10)
            if shell.run(f"grep -E 'completion: (succeeded|failed)|Installation failed' {log}")[0] == 0:
                break
        page("7-finished")
        (output / "installer.log").write_text(shell.run(f"tail -n 400 {log}", 60)[1] + "\n")
        if shell.run(f"grep 'completion: succeeded' {log}")[0] != 0:
            return "the installer did not finish"

        # Only for this test: a root shell on the serial port of the installed system.
        status, details = shell.run(
            "set -x; mkdir -p /target && mount -o subvol=@ /dev/mapper/luks-* /target && mount /dev/vda2 /target/boot && "
            f"mount /dev/vda1 /target/boot/efi && console={PLATFORMS[architecture]['serial']} && "
            "printf 'GRUB_CMDLINE_LINUX=\"console=tty0 systemd.debug_shell=%s\"\\n' $console "
            "> /target/etc/default/grub.d/zz-test.cfg && sed -i \"/^\\tlinux/s/\\$/ console=tty0 systemd.debug_shell=$console/\" "
            "/target/boot/grub/grub.cfg; echo $?; cat /target/etc/fstab /target/etc/crypttab /target/etc/default/locale; "
            "find /target/boot/efi -type f; sed -n '/09_cys ###/,/END.*09_cys/p' /target/boot/grub/grub.cfg; "
            "umount -R /target && sync", 60)
        (output / "installed-files.log").write_text(details + "\n")
        return None if status == 0 else "the installed disk could not be opened"


def unlock(machine, shell, output, name, timeout):
    """Type the disk passphrase until the system carries on."""
    shell.prompt_seen = False  # the system has just started again
    deadline = time.monotonic() + timeout
    pause(15)
    machine.screenshot().save(output / f"{name}-passphrase.png")
    while time.monotonic() < deadline:
        machine.write(PASSPHRASE)
        machine.press("ret")
        if shell.wait_ready(40 * slow):
            return True
    return False


def sign_in(machine, shell, timeout, problems):
    run_checks(shell, [("the sign-in screen appeared", "pgrep -u Debian-gdm gnome-shell")], timeout)
    pause(10)
    check_usb_before_sign_in(machine, shell, problems)
    for _ in range(4):
        # On a slow machine the screen may have gone dark: the first key only wakes
        # it. Escape then goes back to the list of people, whatever was typed before.
        # Nobody is highlighted after that, so click the person instead of pressing Enter.
        machine.press("esc")
        pause(2)
        machine.press("esc")
        pause(1)
        machine.click(SCREEN[0] // 2, 349)
        pause(3)
        machine.write(PASSWORD)
        machine.press("ret")
        pause(15)
        if shell.run(INSTALLED[0][1])[0] == 0:
            return


def check_installed(architecture, work, disk, variables, output, timeout):
    problems = []

    def check(shell, checks, seconds):
        for name, details in run_checks(shell, checks, seconds):
            print(f"  FAILED  {name}\n{details}", flush=True)
            problems.append(name)

    with Computer(architecture, [], work, disk, variables, secure=architecture == "amd64") as machine:
        shell = SerialShell(machine.connect(machine.serial), architecture == "arm64")
        try:
            print("Starting the installed system:", flush=True)
            if not unlock(machine, shell, output, "start", timeout):
                return ["the installed system did not start"]
            print("  ok      the passphrase opened the disk", flush=True)
            sign_in(machine, shell, timeout, problems)
            check(shell, INSTALLED + (SECURE_BOOT if architecture == "amd64" else []), 120 * slow)
            machine.screenshot().save(output / "installed-desktop.png")
            print("Protection:", flush=True)
            check(shell, PROTECTED, 0)
            check_usb_lock(machine, shell, problems)
            print("New tools:", flush=True)
            check(shell, NEW_TOOLS if architecture == "amd64" else NEW_TOOLS[:1] + NEW_TOOLS[2:], 60 * slow)

            print("Going back after a bad update:", flush=True)
            shell.run("touch /etc/this-is-the-broken-one; mv /usr/lib/systemd/systemd /usr/lib/systemd/gone; sync", 60)
            machine.command_qmp("system_reset")
            if not hold_menu(machine, timeout):
                return problems + ["the start-up menu did not appear"]
            pause(.5)
            machine.press("home")
            pause(.5)
            machine.press("down")
            pause(.5)
            machine.screenshot().save(output / "menu.png")
            machine.press("ret")
            pause(1)
            machine.screenshot().save(output / "menu-go-back.png")
            machine.press("ret")
            if not unlock(machine, shell, output, "go-back", timeout):
                return problems + ["going back did not repair the system"]
            check(shell, [
                ("the system went back", "ls -l /var/lib/cys /etc/this-is-the-broken-one; "
                 "test -s /var/lib/cys/went-back-to && ! test -e /etc/this-is-the-broken-one"),
                ("personal files stayed as they were", f"grep -x first {NOTE}")], 400 * slow)
        finally:
            (output / "installed-serial.log").write_text(shell.everything[-400_000:])
            machine.screenshot().save(output / "installed-last.png")
    return problems


def hold_menu(machine, timeout):
    """Press a key until the start-up menu is on the screen, which stops its countdown."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        machine.press("up")
        time.sleep(.2)
        screen = machine.screenshot()
        corner = screen.getpixel((20, screen.height - 20))
        if all(abs(value - wanted) < 6 for value, wanted in zip(corner, MENU_COLOUR)):
            return True
    return False


class Sticks:
    """USB sticks and keyboards to plug in, and what Cys makes of them."""

    def __init__(self, machine, shell):
        self.machine, self.shell = machine, shell

    def plug(self, name):
        stick = self.machine.workdir / f"{name}.img"
        stick.write_bytes(bytes(1 << 20))
        self.machine.command_qmp("blockdev-add", driver="raw", **{
            "node-name": name, "file": {"driver": "file", "filename": str(stick)}})
        self.machine.command_qmp("device_add", driver="usb-storage", drive=name, id=f"{name}-stick")
        pause(5)

    def plug_keyboard(self, name):
        self.machine.command_qmp("device_add", driver="usb-kbd", id=name)
        pause(5)

    def unplug(self, name):
        self.machine.command_qmp("device_del", id=name)
        pause(2)

    def listed(self, kind, device="QEMU USB HARDDRIVE"):
        return self.shell.run(f"usbguard list-devices --{kind} | grep -c '{device}'")[1].strip()

    def stick(self):
        """(refused, allowed, usable)"""
        return self.listed("blocked"), self.listed("allowed"), self.shell.run("ls /sys/block | grep -c '^sd'")[1].strip()

    def log(self):
        return self.shell.run("usbguard list-devices; journalctl -b --no-pager | grep -iE 'usb-prot|usbguard' | tail -n 15")[1]


REFUSED, USABLE = ("1", "0", "0"), ("0", "1", "1")


def check_usb_before_sign_in(machine, shell, problems):
    """At the sign-in screen a stick is refused, and a keyboard works so nobody is locked out."""
    sticks = Sticks(machine, shell)
    before = int(sticks.listed("allowed", "QEMU USB Keyboard") or 0)
    sticks.plug("early")
    stick = sticks.stick()
    sticks.plug_keyboard("late-keyboard")
    keyboard = int(sticks.listed("allowed", "QEMU USB Keyboard") or 0) - before
    if stick == REFUSED and keyboard == 1:
        print("  ok      at the sign-in screen a USB stick is refused and a keyboard works", flush=True)
    else:
        print(f"  FAILED  USB at the sign-in screen: stick {stick}, new keyboards allowed {keyboard}\n{sticks.log()}", flush=True)
        problems.append("the USB lock does not cover the sign-in screen")
    sticks.unplug("early-stick")
    sticks.unplug("late-keyboard")


def check_usb_lock(machine, shell, problems):
    """Plug in a USB stick while the screen is locked, then while it is not."""
    sticks = Sticks(machine, shell)
    shell.run("loginctl lock-sessions")
    pause(6)
    sticks.plug("stranger")
    locked = sticks.stick()
    sticks.unplug("stranger-stick")
    shell.run("loginctl unlock-sessions")
    pause(6)
    sticks.plug("friend")
    unlocked = sticks.stick()
    if (locked, unlocked) == (REFUSED, USABLE):
        print("  ok      a USB stick is refused only while the screen is locked", flush=True)
    else:
        print(f"  FAILED  USB lock (refused, allowed, usable): locked {locked}, unlocked {unlocked}\n{sticks.log()}", flush=True)
        problems.append("the USB lock does not work")


def main():
    parser = argparse.ArgumentParser(description="Install Cys in QEMU and check the installed system.")
    parser.add_argument("iso", type=Path)
    parser.add_argument("--architecture", choices=PLATFORMS, default="amd64")
    parser.add_argument("--slow", type=int, default=1, help="wait this many times longer, without hardware virtualisation")
    parser.add_argument("--output", type=Path, default=Path("install-test"))
    parser.add_argument("--timeout", type=int, default=240, help="seconds allowed for each stage")
    options = parser.parse_args()
    global slow
    slow = options.slow
    options.timeout *= slow
    architecture = options.architecture
    options.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=".") as folder:
        work = Path(folder).resolve()
        disk = work / "disk.qcow2"
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(disk), "40G"], check=True)
        first = shutil.copy(PLATFORMS[architecture]["uefi"][1], work / "first.fd")
        print("Installing:", flush=True)
        problem = install(architecture, options.iso.resolve(), work, disk, first, options.output, options.timeout)
        if problem:
            problems = [problem]
        else:
            print("  ok      the installer finished", flush=True)
            # Fresh firmware settings: the disk must start on a computer that has never seen it.
            # On a PC, also with Secure Boot, which needs Microsoft's keys.
            fresh = "/usr/share/OVMF/OVMF_VARS_4M.ms.fd" if architecture == "amd64" else PLATFORMS[architecture]["uefi"][1]
            second = shutil.copy(fresh, work / "second.fd")
            problems = check_installed(architecture, work, disk, second, options.output, options.timeout)
    print("\nNot ready: " + "; ".join(problems) if problems else "\nAll checks passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
