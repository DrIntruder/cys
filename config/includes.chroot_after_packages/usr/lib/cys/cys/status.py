"""Find out whether the Cys protections are on. Anything unclear is "unknown", never "ok"."""
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import decoys, lab, snapshots

OK, PROBLEM, UNKNOWN, LATER = "ok", "problem", "unknown", "later"


@dataclass
class Check:
    name: str
    state: str
    text: str
    fix: str = ""  # an action for cys-fix
    open: str = ""  # an app that helps


def output(*command):
    """Return what a command prints, or None if it fails."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip()


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def is_live():
    return "boot=live" in (read("/proc/cmdline") or "").split()


def firewall():
    settings, service = read("/etc/ufw/ufw.conf"), output("systemctl", "show", "-P", "ActiveState", "ufw")
    if settings is None or service is None:
        return Check("Firewall", UNKNOWN, "Cys could not check the firewall")
    if "ENABLED=yes" in settings.splitlines() and service == "active":
        return Check("Firewall", OK, "Uninvited connections are blocked")
    return Check("Firewall", PROBLEM, "The firewall is off", "firewall")


def app_limits():
    enabled, service = read("/sys/module/apparmor/parameters/enabled"), \
        output("systemctl", "show", "-P", "ActiveState", "apparmor")
    if enabled is None or service is None:
        return Check("App limits", UNKNOWN, "Cys could not check AppArmor")
    if enabled == "Y" and service == "active":
        return Check("App limits", OK, "AppArmor limits what system programs can touch")
    if is_live():  # Debian does not use AppArmor in systems that run from an ISO
        return Check("App limits", LATER, "Start once Cys is installed")
    return Check("App limits", PROBLEM, "AppArmor is off", "app-limits")


def updates():
    if is_live():
        return Check("Security updates", LATER, "Start once Cys is installed")
    setting = output("apt-config", "shell", "ON", "APT::Periodic::Unattended-Upgrade")
    if setting is None:
        return Check("Security updates", UNKNOWN, "Cys could not check the update settings")
    if setting == "ON='1'":
        return Check("Security updates", OK, "Installed by themselves every day")
    return Check("Security updates", PROBLEM, "Automatic updates are off", "updates")


def secure_boot():
    if not Path("/sys/firmware/efi").exists():
        return Check("Secure Boot", UNKNOWN, "This computer did not start in UEFI mode")
    state = output("mokutil", "--sb-state") or ""
    if "enabled" in state:
        return Check("Secure Boot", OK, "Only trusted start-up software can run")
    if "disabled" in state:
        return Check("Secure Boot", PROBLEM, "Off. You can turn it on in the computer's UEFI settings")
    return Check("Secure Boot", UNKNOWN, "Cys could not check Secure Boot")


def encryption():
    if is_live():
        return Check("Disk encryption", LATER, "Set up when you install Cys")
    source = output("findmnt", "-no", "SOURCE", "/")
    kinds = output("lsblk", "-nso", "TYPE", source.split("[")[0]) if source else None
    if kinds is None:
        return Check("Disk encryption", UNKNOWN, "Cys could not check the disk")
    if "crypt" in kinds.split():
        return Check("Disk encryption", OK, "Your files are unreadable without your passphrase")
    return Check("Disk encryption", PROBLEM, "Anyone who takes this computer could read your files")


def usb_lock():
    """USBGuard refuses new USB devices when GNOME (locked screen) or cys-usb-door (sign-in screen) asks it to."""
    wanted = output("gsettings", "get", "org.gnome.desktop.privacy", "usb-protection")
    services = output("systemctl", "show", "-P", "ActiveState", "usbguard", "cys-usb-door")
    if not Path("/sys/bus/usb/devices/usb1").exists():
        return Check("USB lock", OK, "This computer has no USB")
    if wanted is None or services is None:
        return Check("USB lock", UNKNOWN, "Cys could not check the USB lock")
    if wanted == "true" and services.split() == ["active", "active"]:
        return Check("USB lock", OK, "New USB drives are refused at the sign-in screen and while the screen is locked")
    return Check("USB lock", PROBLEM, "The USB lock is off", "usb-lock")


def site_blocking_is_on():
    return Path("/etc/NetworkManager/conf.d/cys-site-blocking.conf").exists()


def time_machine():
    if is_live():
        return Check("File Time Machine", LATER, "Starts once Cys is installed")
    if not snapshots.HOME.is_dir():
        return Check("File Time Machine", UNKNOWN, "This disk was not set up by the Cys installer")
    if output("systemctl", "show", "-P", "ActiveState", "cys-snapshots.timer") != "active":
        return Check("File Time Machine", PROBLEM, "Earlier versions are not being kept", "time-machine")
    kept = snapshots.names(snapshots.HOME)
    if not kept:
        return Check("File Time Machine", OK, "The first version is kept within an hour")
    hours = (datetime.now() - snapshots.when(kept[0])).total_seconds() / 3600
    # The timer runs when the computer is on, so a gap after it was off is normal for a while.
    if hours > 48:
        return Check("File Time Machine", PROBLEM, "No new version has been kept for two days", "time-machine")
    return Check("File Time Machine", OK, f"{len(kept)} earlier versions of your files are kept")


def decoy_alarm():
    home = Path.home()
    if (home / ".config/cys/decoys-off").exists():
        return Check("Decoy alarm", PROBLEM, "The decoy alarm is off. Turn it on below")
    service = output("systemctl", "show", "-P", "ActiveState", "cys-watch")
    if service is None:
        return Check("Decoy alarm", UNKNOWN, "Cys could not check the decoy alarm")
    if service != "active":
        return Check("Decoy alarm", PROBLEM, "Nothing is watching the decoy files", "decoy-alarm")
    here = sum((home / name).exists() for name in decoys.FILES)
    if not here and home != Path("/root"):
        return Check("Decoy alarm", UNKNOWN, "The decoy files are added the next time you sign in")
    return Check("Decoy alarm", OK, "Fake files catch programs that look for your secrets")


def backup():
    if is_live():
        return Check("Backup", LATER, "Set up once Cys is installed")
    last = output("gsettings", "get", "org.gnome.DejaDup", "last-backup")
    if last is None:
        return Check("Backup", UNKNOWN, "Cys could not check your backups")
    made = re.search(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", last)
    if not made:
        return Check("Backup", PROBLEM, "Your files are only on this disk. Back up to a USB drive", open="org.gnome.DejaDup.desktop")
    days = (datetime.now(timezone.utc) - datetime.fromisoformat(made.group() + "+00:00")).days
    text = "today" if days < 1 else "yesterday" if days == 1 else f"{days} days ago"
    return Check("Backup", OK if days <= 14 else PROBLEM, f"Last backup {text}", open="" if days <= 14 else "org.gnome.DejaDup.desktop")


def all_checks():
    return [firewall(), app_limits(), updates(), secure_boot(), encryption(), usb_lock(), time_machine(), decoy_alarm(), backup()]


def lab_is_on():
    return lab.ON.exists()


def headline(checks):
    if lab_is_on():
        return "Protections are off", "You started the Virus Lab. Restart to get a clean, protected Cys."
    problems = sum(check.state == PROBLEM for check in checks)
    unknown = sum(check.state == UNKNOWN for check in checks)
    if problems:
        return ("1 thing needs your attention" if problems == 1 else f"{problems} things need your attention"), ""
    if unknown:
        return "No problems found", "Some checks could not run."
    return "This computer is protected", ""
