"""Find out whether the Cys protections are on. Anything unclear is "unknown", never "ok"."""
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import lab

OK, PROBLEM, UNKNOWN, LATER = "ok", "problem", "unknown", "later"


@dataclass
class Check:
    name: str
    state: str
    text: str
    fix: str = ""  # an action for cys-fix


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


def all_checks():
    return [firewall(), app_limits(), updates(), secure_boot(), encryption()]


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
