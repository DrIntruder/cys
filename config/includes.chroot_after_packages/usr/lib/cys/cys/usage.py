"""Which apps used the camera, microphone and internet. Kept only on this computer, for two weeks."""
import json
import os
import re
import subprocess
import time
from datetime import date, timedelta
from pathlib import Path

STORE = Path.home() / ".local/state/cys/usage.json"
SYSTEM = Path("/var/lib/cys/week.json")
EVERY = 30  # seconds between looks
KEEP = 14
QUIET = re.compile(r"^(gnome-shell|gsd-|xdg-desktop-portal|wireplumber|pipewire|GNOME Settings|gnome-control-c)", re.I)


def output(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def listening(dump):
    """Apps recording sound now, from pw-dump."""
    found = set()
    try:
        objects = json.loads(dump)
    except ValueError:
        return found
    for item in objects:
        info = item.get("info") or {}
        details = info.get("props") or {}
        if details.get("media.class") != "Stream/Input/Audio" or info.get("state") != "running":
            continue
        name = details.get("application.name") or details.get("node.name") or "An app"
        # Volume meters listen to what the speakers play, not to the microphone.
        if str(details.get("stream.monitor", "")).lower() == "true" or str(details.get("stream.capture.sink", "")).lower() == "true" \
                or QUIET.match(name):
            continue
        found.add(name)
    return found


def filming(dump):
    """Apps that get camera pictures through the desktop, from pw-dump. Those never open the camera themselves."""
    found = set()
    try:
        objects = json.loads(dump)
    except ValueError:
        return found
    details = {item.get("id"): (item.get("info") or {}).get("props") or {} for item in objects}
    for item in objects:
        info = item.get("info") or {}
        if not str(item.get("type", "")).endswith("Link") or info.get("state") not in ("active", "paused"):
            continue
        source, app = details.get(info.get("output-node-id"), {}), details.get(info.get("input-node-id"), {})
        # A shared screen is a video source as well, but not a camera.
        if source.get("media.class") != "Video/Source" or not (source.get("media.role") == "Camera" or "device.api" in source):
            continue
        owner = details.get(app.get("client.id"), {})
        name = app.get("application.name") or owner.get("application.name") or app.get("node.name") or "An app"
        if not QUIET.match(name):
            found.add(name)
    return found


def watching(proc=Path("/proc")):
    """This person's programs that have a camera open."""
    found = set()
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            opened = any(re.match(r"/dev/(video|media)\d+$", os.readlink(link)) for link in (entry / "fd").iterdir())
            if opened:
                name = (entry / "comm").read_text().strip()
                if not QUIET.match(name):
                    found.add(name)
        except OSError:
            continue
    return found


def online(said):
    """Programs connected to other computers now, from ss."""
    found = set()
    for line in said.splitlines():
        parts = line.split()
        owner = re.search(r'users:\(\("([^"]+)"', line)
        if owner and len(parts) >= 4 and not re.match(r"^(127\.|\[::1\]|\[::ffff:127\.)", parts[3]):
            found.add(owner[1])
    return found


def add(days, today, seen, every=EVERY):
    """Count what is in use now towards today, and forget old days."""
    day = days.setdefault(today.isoformat(), {"camera": {}, "microphone": {}, "internet": {}})
    for kind, names in seen.items():
        for name in names:
            day[kind][name] = day[kind].get(name, 0) + every
    for old in [key for key in days if key < (today - timedelta(days=KEEP)).isoformat()]:
        del days[old]
    return days


def load(path=STORE):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def collect():
    """Look every half minute for as long as the person is signed in."""
    STORE.parent.mkdir(parents=True, exist_ok=True)
    while True:
        dump = output("pw-dump")
        seen = {"camera": watching() | filming(dump), "microphone": listening(dump),
                "internet": online(output("ss", "-Htnp", "state", "established"))}
        if any(seen.values()):
            days = add(load(), date.today(), seen)
            fresh = STORE.with_suffix(".new")
            fresh.write_text(json.dumps(days))
            fresh.chmod(0o600)
            fresh.rename(STORE)
        time.sleep(EVERY)


def week(days, today, length=7):
    """Seconds of use over the last days, for each kind, most used first."""
    first = (today - timedelta(days=length - 1)).isoformat()
    total = {"camera": {}, "microphone": {}, "internet": {}}
    for day, kinds in days.items():
        if day >= first:
            for kind, names in kinds.items():
                for name, seconds in names.items():
                    total[kind][name] = total[kind].get(name, 0) + seconds
    return {kind: sorted(names.items(), key=lambda item: -item[1]) for kind, names in total.items()}


def spoken(seconds):
    minutes = round(seconds / 60)
    if minutes < 2:
        return "about a minute"
    if minutes < 60:
        return f"about {minutes} minutes"
    hours = round(minutes / 60)
    return "about an hour" if hours == 1 else f"about {hours} hours"


def system_facts(journal, usb, packages, alarms, now):
    """What Cys stopped and fixed this week, from the system's logs."""
    since = now - 7 * 86400
    refused = len(re.findall(r"target\.new='block'", usb)) - len(re.findall(r"target\.new='allow'.*target\.old='block'", usb))
    limit = time.strftime("%Y-%m-%d", time.localtime(since))
    updated = {line.split()[3].split(":")[0] for line in packages.splitlines() if " upgrade " in line and line[:10] >= limit}
    recent = []
    for line in alarms.splitlines():
        try:
            alarm = json.loads(line)
        except ValueError:
            continue
        if alarm.get("time", 0) >= since:
            recent.append(alarm["program"])
    return {"made": now, "connections": len(re.findall(r"\[UFW BLOCK\]", journal)), "usb": max(0, refused),
            "updates": len(updated), "alarms": recent}
