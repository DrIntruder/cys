"""Run a suspicious file and report what it did.

This is only ever used inside the Virus Lab, where Cys runs in a throwaway
virtual machine with its protections off.
"""
import os
import platform
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

ON = Path("/run/cys/virus-lab-on")
REFUSED = Path("/run/cys/virus-lab-refused")
LOOKUPS = Path("/run/cys/lookups")
PRACTICE = Path("/usr/share/cys/practice-virus.sh")

# How a program finds the desktop, so that documents can open.
DESKTOP = ("WAYLAND_DISPLAY", "DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "XDG_CURRENT_DESKTOP")
CALLS = "execve,open,openat,creat,rename,renameat,renameat2,unlink,unlinkat,connect"
IGNORED = ("/dev/", "/proc/", "/sys/")
STARTUP = re.compile(
    r"/\.config/(autostart|systemd/user)/|/\.(bashrc|profile|bash_profile|zshrc)$"
    r"|^/(etc|usr/lib|lib)/systemd/system/|^/etc/(cron|init\.d/|rc\.local|profile\.d/|xdg/autostart/|ld\.so\.preload)"
    r"|^/var/spool/cron/")
MACHINES = {0x3E: "x86_64", 0x03: "i686", 0xB7: "aarch64", 0x28: "armv7l"}
NAMES = {"x86_64": "Intel and AMD PCs", "i686": "older 32-bit PCs", "aarch64": "64-bit ARM computers",
         "armv7l": "32-bit ARM devices"}


# Files that do harm through the program that opens them.
OPENERS = {
    "evince": (".pdf", ".ps", ".eps", ".djvu"),
    "libreoffice": (".doc", ".docx", ".docm", ".odt", ".rtf", ".xls", ".xlsx", ".xlsm", ".ods", ".csv", ".ppt", ".pptx", ".pptm", ".odp"),
    "firefox-esr": (".html", ".htm", ".svg", ".xhtml"),
    "vlc": (".mp4", ".mkv", ".avi", ".mov", ".mp3", ".wav", ".m3u", ".webm"),
}
# What those programs write for themselves each time they start.
OWN_FILES = re.compile(r"/\.(cache|mozilla)/|/\.config/(mozilla|libreoffice|evince|vlc|dconf|pulse|fontconfig|ibus)/"
                       r"|/\.local/(share/(recently-used|gvfs-metadata|vlc)|state/)|^/(tmp|run|var/tmp)/|/\.~lock\.")

# Firefox contacts its maker each time it starts, whatever page it opens.
OWN_CONTACTS = re.compile(r"(^|\.)(mozilla\.(com|org|net)|firefox\.com)$")


class CannotRun(Exception):
    """The file cannot run here. The message says why, for the person to read."""


@dataclass
class Report:
    name: str
    startup: list = field(default_factory=list)
    contacts: list = field(default_factory=list)
    changed: list = field(default_factory=list)
    deleted: list = field(default_factory=list)
    programs: list = field(default_factory=list)
    stopped: bool = False  # still running when the time was up

    def findings(self):
        """What to show: a plain sentence and its details, most worrying first."""
        def count(items, one, many):
            return one if len(items) == 1 else many.format(len(items))

        found = []
        if self.startup:
            found.append(("Tried to start itself every time the computer starts", self.startup))
        if self.contacts:
            found.append((count(self.contacts, "Tried to contact 1 internet address",
                                "Tried to contact {} internet addresses"), self.contacts))
        if self.deleted:
            found.append((count(self.deleted, "Deleted 1 file", "Deleted {} files"), self.deleted))
        if self.changed:
            found.append((count(self.changed, "Created or changed 1 file", "Created or changed {} files"), self.changed))
        if self.programs:
            found.append((count(self.programs, "Started 1 other program", "Started {} other programs"), self.programs))
        if self.stopped:
            found.append(("Was still running when the time was up", []))
        return found

    def as_dict(self):
        return asdict(self)


def command_for(path):
    """Work out how to run a file, or explain why it cannot run."""
    with open(path, "rb") as file:
        head = file.read(64)
    suffix = path.suffix.lower()
    if head[:4] == b"\x7fELF":
        little = head[5] != 2
        machine = MACHINES.get(int.from_bytes(head[18:20], "little" if little else "big"), "unknown")
        here = platform.machine()
        if machine != here and not (machine == "i686" and here == "x86_64"):
            raise CannotRun(f"This program is made for {NAMES.get(machine, 'another kind of computer')}. "
                            f"This Cys runs on {NAMES.get(here, here)}, so it cannot start here.")
        return [str(path), "--appimage-extract-and-run"] if suffix == ".appimage" else [str(path)]
    if head[:2] == b"MZ":
        raise CannotRun("This is a Windows program. It cannot run on Linux, so testing it needs a Windows "
                        "virtual machine.")
    if head[:8] == b"!<arch>\n":
        return ["sudo", "-n", "dpkg", "--install", str(path)]
    if head[:2] == b"#!":
        return [str(path)]
    if suffix in (".sh", ".bash"):
        return ["bash", str(path)]
    if suffix == ".py":
        return ["python3", str(path)]
    for program, endings in OPENERS.items():
        if suffix in endings:
            return [program, str(path)]
    raise CannotRun("The Virus Lab can run Linux programs, scripts, .deb packages and AppImages, and open documents, "
                    "web pages and videos. It does not know this kind of file.")


def read_trace(lines, start, ignore=()):
    """Turn strace output into lists of what happened."""
    seen = {"changed": {}, "deleted": {}, "programs": {}, "contacts": {}}
    folders = {}

    def note(kind, value):
        if kind in ("changed", "deleted") and (value.startswith(IGNORED) or value in ignore):
            return
        seen[kind][value] = True

    pending = {}
    for line in lines:
        pid, _, call = line.strip().partition(" ")
        call = call.strip()
        # A call interrupted by another program is written in two parts.
        if call.endswith("<unfinished ...>"):
            pending[pid] = call[:-len("<unfinished ...>")].rstrip()
            continue
        resumed = re.match(r"<\.\.\. \w+ resumed>(.*)", call)
        if resumed:
            call = pending.pop(pid, "") + resumed.group(1)
        match = re.match(r"(\w+)\((.*)\)\s+= (-?\d+)(.*)", call)
        if not match:
            continue
        name, arguments, result = match.group(1), match.group(2), int(match.group(3))
        if name == "connect":
            address = re.search(r'sin_port=htons\((\d+)\), sin_addr=inet_addr\("([^"]+)"\)', arguments) or \
                re.search(r'sin6_port=htons\((\d+)\).*?inet_pton\(AF_INET6, "([^"]+)"', arguments)
            if address and not address.group(2).startswith(("127.", "192.0.2.")) and address.group(2) != "::1":
                note("contacts", f"{address.group(2)} (port {address.group(1)})")
            continue
        if result < 0:
            continue
        paths = [os.path.normpath(os.path.join(folders.get(pid, start), text.encode().decode("unicode_escape", "replace")))
                 for text in re.findall(r'"((?:[^"\\]|\\.)*)"', arguments)]
        if not paths:
            continue
        if name == "execve":
            note("programs", paths[0])
        elif name.startswith("unlink"):
            if "AT_REMOVEDIR" not in arguments:
                note("deleted", paths[0])
        elif name.startswith("rename"):
            note("changed", paths[1])
        elif name == "creat" or re.search(r"O_WRONLY|O_RDWR", arguments):
            note("changed", paths[0])
    return {kind: list(values) for kind, values in seen.items()}


def run(path, seconds=60, on_start=None):
    """Run a file as the signed-in user, watch it, and return a Report."""
    path = Path(path).resolve()
    with tempfile.TemporaryDirectory(prefix="cys-lab-") as work:
        trace = Path(work) / "trace"
        sample = Path.home() / "VirusLab" / path.name
        sample.parent.mkdir(exist_ok=True)
        if sample != path:
            shutil.copy(path, sample)
        sample.chmod(0o755)
        command = command_for(sample)
        lookups_before = len(LOOKUPS.read_text().splitlines()) if LOOKUPS.exists() else 0
        user = os.environ.get("USER", "harry")
        # strace runs as root so that a virus asking for more rights gets them, as it would for real.
        process = subprocess.Popen(
            ["sudo", "-n", "timeout", "--kill-after=3", str(seconds), "strace", "-f", "-qq", "-s", "4096",
             "-e", f"trace={CALLS}", "-e", "signal=none", "-o", str(trace), "-u", user,
             "-E", f"HOME={Path.home()}", "-E", f"USER={user}", "-E", f"LOGNAME={user}",
             *[part for name in DESKTOP if name in os.environ for part in ("-E", f"{name}={os.environ[name]}")], *command],
            cwd=sample.parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
        if on_start:
            on_start(process)
        status = process.wait()
        subprocess.run(["sudo", "-n", "chmod", "a+r", str(trace)], check=False)
        lines = trace.read_text(errors="replace").splitlines() if trace.exists() else []
        names = LOOKUPS.read_text().splitlines()[lookups_before:] if LOOKUPS.exists() else []

    seen = read_trace(lines, str(sample.parent), ignore=(str(sample),))
    if command[0] in OPENERS:
        seen["changed"] = [file for file in seen["changed"] if not OWN_FILES.search(file)]
        seen["deleted"] = [file for file in seen["deleted"] if not OWN_FILES.search(file)]
        seen["programs"] = [program for program in seen["programs"] if command[0].split("-")[0] not in program]
        names = [name for name in names if not OWN_CONTACTS.search(name)]
    report = Report(path.name, stopped=status in (124, 137))
    report.changed, report.deleted = seen["changed"], seen["deleted"]
    report.programs = [program for program in seen["programs"] if program != str(sample)]
    report.contacts = list(dict.fromkeys(names)) + seen["contacts"]
    report.startup = [file for file in report.changed if STARTUP.search(file)]
    return report


def stop(process):
    """End a run early, with everything the file started."""
    subprocess.run(["sudo", "-n", "pkill", "--signal", "INT", "--session", str(process.pid)], check=False)
