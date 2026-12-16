"""Which apps were added, what each one changed, and how to take it back."""
import configparser
import gzip
import os
import re
import stat
import subprocess
from datetime import datetime
from pathlib import Path

HISTORY = Path("/var/log/apt")
NAME = re.compile(r"^[a-z0-9][a-z0-9+.-]+$")


def output(*command):
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=60, env={**os.environ, "LC_ALL": "C.UTF-8"})
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout


def parse_history(text):
    """Apps a person added, from apt's own log. Skips what came with Cys."""
    found = []
    for block in text.split("\n\n"):
        entry = dict(line.split(": ", 1) for line in block.strip().splitlines() if ": " in line)
        if "Install" not in entry or not ("Requested-By" in entry or "packagekit" in entry.get("Commandline", "")):
            continue
        asked, brought = [], []
        for name, details in re.findall(r"([a-z0-9][a-z0-9+.-]+):\w+ \(([^)]*)\)", entry["Install"]):
            (brought if "automatic" in details else asked).append(name)
        if asked:
            found.append({"when": datetime.strptime(re.sub(r"\s+", " ", entry["Start-Date"]), "%Y-%m-%d %H:%M:%S"),
                          "asked": asked, "brought": brought})
    return found


def installed_packages():
    lines = output("dpkg-query", "-W", "-f", "${Package} ${db:Status-Status}\n").splitlines()
    return {line.split()[0] for line in lines if line.endswith(" installed")}


def apps(folder=HISTORY, present=None):
    """Added apps that are still here, newest first."""
    present = installed_packages() if present is None else present
    found = []
    for path in sorted(folder.glob("history.log*")):
        try:
            text = gzip.decompress(path.read_bytes()).decode() if path.suffix == ".gz" else path.read_text()
        except (OSError, EOFError):
            continue
        for entry in parse_history(text):
            asked = [name for name in entry["asked"] if name in present]
            if asked:
                found.append({**entry, "asked": asked, "brought": [name for name in entry["brought"] if name in present]})
    return sorted(found, key=lambda entry: entry["when"], reverse=True)


def changes(packages):
    """What packages added that matters for safety, in plain words: (sentence, details)."""
    files = [line for line in output("dpkg", "-L", *packages).splitlines() if line.startswith("/")]
    services = sorted({Path(file).name for file in files if re.match(r"(/usr)?/lib/systemd/system/[^/]+\.(service|timer|socket)$", file)
                       and "@" not in file})
    running = [name for name in services if output("systemctl", "is-enabled", name).strip() == "enabled"]
    starting = running + [file for file in files if file.startswith("/etc/xdg/autostart/")]
    powerful = [file for file in files if file.startswith("/etc/sudoers.d/")]
    for file in files:
        try:
            mode = os.lstat(file).st_mode
        except OSError:
            continue
        if stat.S_ISREG(mode) and mode & (stat.S_ISUID | stat.S_ISGID):
            powerful.append(file)
    commands = [file for file in files if re.match(r"/usr/(s?bin|games)/", file)]
    said = []
    if starting:
        said.append(("Starts by itself with the computer", starting))
    if powerful:
        said.append(("Has parts that can act as administrator", powerful))
    if commands:
        said.append((f"Added {len(commands)} command{'s' if len(commands) > 1 else ''}", commands))
    return said


def simulate(*arguments):
    """The packages apt would remove, or None if it refuses."""
    said = output("apt-get", "-s", "purge", *arguments)
    return set(re.findall(r"^(?:Purg|Remv) (\S+)", said, re.M)) or None


def plan(asked, brought):
    """What to remove to undo an app. Returns (packages, None) or (None, why not)."""
    removed = simulate(*asked)
    if removed is None:
        return None, "The package system could not plan this."
    others = removed - set(asked) - set(brought)
    if others:
        return None, "Other apps need it: " + ", ".join(sorted(others)[:5]) + "."
    unneeded = (simulate("--autoremove", *asked) or set()) & set(brought)
    chosen = sorted(set(asked) | unneeded)
    if (simulate(*chosen) or set()) - set(chosen) - set(brought):
        chosen = sorted(asked)
    return chosen, None


ABILITIES = [  # section, key, pattern, words
    ("Context", "filesystems", r"^(host|home|~/?)(:(rw|create))?$", "Can open and change all your files"),
    ("Context", "filesystems", r"^(host|home|~/?):ro$", "Can read all your files"),
    ("Context", "devices", r"^all$", "Can use your camera and other devices"),
    ("Context", "sockets", r"^pulseaudio$", "Can play sound and use your microphone"),
    ("Context", "sockets", r"^x11$", "Can see what you type in some older apps"),
    ("Context", "shared", r"^network$", "Can use the internet"),
]


def abilities(permissions):
    """What a Flatpak app may do, from "flatpak info --show-permissions"."""
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    try:
        parser.read_string(permissions)
    except configparser.Error:
        return ["Cys could not read what it may do"]
    said = []
    for section, key, pattern, words in ABILITIES:
        values = parser.get(section, key, fallback="").split(";")
        if any(re.match(pattern, value) for value in values) and words not in said:
            said.append(words)
    return said or ["Cannot use the internet or open your files by itself"]


def flatpaks():
    found = []
    for line in output("flatpak", "list", "--app", "--columns=application,name,size,installation").splitlines():
        parts = line.split("\t")
        if len(parts) == 4:
            found.append(dict(zip(("id", "name", "size", "installation"), parts)))
    return found
