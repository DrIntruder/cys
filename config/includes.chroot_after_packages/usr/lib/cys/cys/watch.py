"""Watch the decoy files. A program that opens one is frozen until the person says what to do.

The kernel (fanotify) asks this service before it lets a program open a decoy, so
the program never gets the contents. Only root can run this.
"""
import ctypes
import json
import os
import pwd
import re
import select
import signal
import stat
import struct
import subprocess
import threading
import time
from pathlib import Path

from . import decoys, replay

ALARMS = Path("/run/cys/alarms")
CGROUPS = Path("/sys/fs/cgroup")
OPEN_PERMISSION, CLASS_CONTENT, CLOSE_ON_EXEC, ADD, DONT_FOLLOW = 0x10000, 0x4, 0x1, 0x1, 0x4
ALLOW, DENY = 1, 2
EVENT = struct.Struct("=IBBHQii")
# Programs that go through every file for a living.
TRUSTED = re.compile(r"^/usr/(libexec/(localsearch|tracker)[\w.-]*|bin/(nautilus|baobab)|lib/cys/.*)$")


# Small tools that scripts use. The script that started one is what the person needs to know.
TOOLS = re.compile(r"^(cat|cp|mv|dd|head|tail|base64|xxd|od|tar|gzip|zip|7z|openssl|gpg|curl|wget|rsync|scp|grep|strings|sha256sum)$")


def program(pid):
    """What a process is: its program file, a name a person would recognise, and its owner."""
    base = Path(f"/proc/{pid}")
    try:
        path = os.readlink(base / "exe")
        words = (base / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
        words = [word.decode("utf-8", "replace") for word in words]
        owner = base.stat().st_uid
    except OSError:
        return {"path": "", "name": "a program that has already closed", "uid": -1, "command": ""}
    name = Path(path).name
    # For python3 thief.py the script is the answer, not Python.
    if re.fullmatch(r"(python[\d.]*|bash|dash|sh|zsh|perl|node|ruby)", name):
        name = next((Path(word).name for word in words[1:] if not word.startswith("-")), name)
    if TOOLS.match(name):
        parent = starter(pid)
        if parent:
            name = f"{parent} (using {name})"
    return {"path": path, "name": name[:80], "uid": owner, "command": " ".join(words)[:300]}


def starter(pid):
    """The script that started a small tool, or None if a person typed it."""
    try:
        parent = int(Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[1])
        words = Path(f"/proc/{parent}/cmdline").read_bytes().rstrip(b"\0").decode("utf-8", "replace").split("\0")
    except (OSError, ValueError, IndexError):
        return None
    if not re.search(r"(python[\d.]*|bash|dash|sh|zsh|perl|node|ruby)$", words[0]):
        return None
    return next((Path(word).name for word in words[1:] if not word.startswith("-")), None)


def group_of(pid):
    """The control group that holds only this app, or None if freezing it would freeze the desktop too."""
    try:
        path = Path(f"/proc/{pid}/cgroup").read_text().strip().rpartition("::")[2]
    except OSError:
        return None
    if "/app.slice/" not in path or not path.endswith((".scope", ".service")) or "gnome-shell" in path or "org.gnome.Shell" in path:
        return None
    folder = CGROUPS / path.lstrip("/")
    return folder if (folder / "cgroup.freeze").exists() else None


def family(pid):
    """A process and everything it started."""
    children = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                parent = int((entry / "stat").read_text().rpartition(")")[2].split()[1])
            except (OSError, ValueError, IndexError):
                continue
            children.setdefault(parent, []).append(int(entry.name))
    found, waiting = [], [pid]
    while waiting:
        at = waiting.pop()
        found.append(at)
        waiting += children.get(at, [])
    return found


class Held:
    """A frozen program."""

    def __init__(self, pid):
        self.group, self.processes = group_of(pid), []
        if self.group:
            (self.group / "cgroup.freeze").write_text("1")
        elif pid > 1:
            self.processes = family(pid)
            self.send(signal.SIGSTOP)

    def send(self, number):
        for pid in self.processes:
            try:
                os.kill(pid, number)
            except ProcessLookupError:
                pass

    def stop(self):
        if self.group and self.group.exists():
            (self.group / "cgroup.kill").write_text("1")
        self.send(signal.SIGKILL)

    def go_on(self):
        if self.group and self.group.exists():
            (self.group / "cgroup.freeze").write_text("0")
        self.send(signal.SIGCONT)


class Watcher:
    def __init__(self, homes=None, alarms=ALARMS, protect=None):
        self.homes, self.alarms = homes, alarms
        self.protect = protect or (lambda: subprocess.run(["/usr/libexec/cys-snapshots", "protect"], check=False))
        self.marked, self.held, self.allowed = {}, {}, set()
        self.count = 0
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.fd = self.libc.fanotify_init(CLASS_CONTENT | CLOSE_ON_EXEC, os.O_RDONLY | os.O_CLOEXEC)
        if self.fd < 0:
            raise OSError(ctypes.get_errno(), "fanotify is not available")
        alarms.mkdir(parents=True, exist_ok=True)

    def people(self):
        if self.homes is not None:
            return self.homes
        return [(entry.pw_uid, entry.pw_dir) for entry in pwd.getpwall()
                if 1000 <= entry.pw_uid < 60000 and entry.pw_dir.startswith("/home/")]

    def mark(self):
        """Start watching decoys that are new."""
        for uid, home in self.people():
            for name in decoys.FILES:
                path = Path(home) / name
                try:
                    details = path.lstat()
                except OSError:
                    continue
                key = (details.st_dev, details.st_ino)
                if key in self.marked or not stat.S_ISREG(details.st_mode) or details.st_uid != uid or details.st_nlink != 1:
                    continue
                done = self.libc.fanotify_mark(self.fd, ADD | DONT_FOLLOW, ctypes.c_uint64(OPEN_PERMISSION), -100, os.fsencode(path))
                if done == 0:
                    self.marked[key] = str(path)

    def events(self):
        data = os.read(self.fd, 8192)
        while len(data) >= EVENT.size:
            size, _version, _, _, mask, fd, pid = EVENT.unpack_from(data)
            data = data[size:]
            if fd < 0:
                continue
            try:
                details = os.fstat(fd)
                self.decide(fd, pid, self.marked.get((details.st_dev, details.st_ino), "a decoy"), mask)
            finally:
                os.close(fd)

    def answer(self, fd, choice):
        os.write(self.fd, struct.pack("=iI", fd, choice))

    def decide(self, fd, pid, path, _mask):
        who = program(pid)
        if pid == os.getpid() or (TRUSTED.match(who["path"]) and os.stat(who["path"]).st_uid == 0) \
                or (who["path"], who["uid"]) in self.allowed:
            self.answer(fd, ALLOW)
            return
        group = group_of(pid)
        if any((group and held.group == group) or pid in held.processes for held, _ in self.held.values()):
            self.answer(fd, DENY)
            return
        try:
            held = Held(pid)
        finally:
            self.answer(fd, DENY)  # whatever happens, the program does not get the file
        self.count += 1
        number = f"{int(time.time())}-{self.count}"
        self.held[number] = (held, who)
        threading.Thread(target=self.protect, daemon=True).start()
        kind = replay.secret(path) or "a photo"
        alarm = {"id": number, "time": time.time(), "program": who["name"], "path": who["path"], "command": who["command"],
                 "uid": who["uid"], "file": path, "kind": kind}
        with open("/var/log/cys-alarms.jsonl" if self.homes is None else self.alarms / "log.jsonl", "a") as log:
            log.write(json.dumps(alarm) + "\n")
        hidden = self.alarms / f".{number}"
        hidden.write_text(json.dumps(alarm))
        hidden.chmod(0o644)
        hidden.rename(self.alarms / f"{number}.json")

    def answers(self):
        """Do what the person chose. Only root can write these files."""
        for number, (held, who) in list(self.held.items()):
            for choice in ("stop", "continue"):
                file = self.alarms / f"{number}.{choice}"
                if file.exists():
                    if choice == "stop":
                        held.stop()
                    else:
                        self.allowed.add((who["path"], who["uid"]))
                        held.go_on()
                    file.unlink()
                    (self.alarms / f"{number}.json").unlink(missing_ok=True)
                    del self.held[number]
                    break

    def run(self, until=None):
        poller, looked = select.poll(), 0.0
        poller.register(self.fd, select.POLLIN)
        while until is None or not until():
            if time.monotonic() - looked > 5:
                self.mark()
                looked = time.monotonic()
            if poller.poll(300):
                self.events()
            self.answers()
