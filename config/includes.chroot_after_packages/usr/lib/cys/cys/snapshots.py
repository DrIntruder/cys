"""Earlier versions of personal files and of the system, kept as Btrfs snapshots.

Snapshots are read-only and belong to root, so a program running as the user,
ransomware included, can read its own old files but cannot change or delete them.
"""
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path("/.snapshots")
HOME, SYSTEM = ROOT / "home", ROOT / "system"
HOLD = ROOT / "keep-everything"  # while this exists, no earlier version is tidied away
HOLD_FOR = timedelta(days=30)
STAMP = "%Y-%m-%d_%H%M%S"
KEEP_SYSTEM = 5
REUSE = timedelta(minutes=30)  # one update can run the package tools many times


def when(name):
    """The time a snapshot was made, or None if this is not one of ours."""
    try:
        return datetime.strptime(name, STAMP)
    except ValueError:
        return None


def names(folder):
    """Snapshot names, newest first."""
    if not folder.is_dir():
        return []
    return sorted((entry.name for entry in folder.iterdir() if when(entry.name)), reverse=True)


def to_delete(existing, now):
    """Which personal-file snapshots are no longer needed.

    Keeps one an hour for a day, one a day for a week and one a week for a month.
    """
    keep, seen = set(), set()
    for name in sorted(existing, reverse=True):
        made = when(name)
        age = now - made
        if age < timedelta(days=1):
            slot = ("hour", made.strftime("%Y-%m-%d %H"))
        elif age < timedelta(days=7):
            slot = ("day", made.strftime("%Y-%m-%d"))
        elif age < timedelta(days=31):
            slot = ("week", made.strftime("%G-%V"))
        else:
            continue
        if slot not in seen:
            seen.add(slot)
            keep.add(name)
    return sorted(set(existing) - keep)


def btrfs(*arguments):
    subprocess.run(["btrfs", *map(str, arguments)], check=True, stdout=subprocess.DEVNULL)


def setup():
    for folder in (HOME, SYSTEM):
        folder.mkdir(mode=0o755, exist_ok=True)


def take(source, folder, now):
    target = folder / now.strftime(STAMP)
    btrfs("subvolume", "snapshot", "-r", source, target)
    return target


def keep_home(now=None):
    now = now or datetime.now()
    take("/home", HOME, now)
    if on_hold(now):
        return
    for name in to_delete(names(HOME), now):
        btrfs("subvolume", "delete", HOME / name)


def on_hold(now):
    """After an alarm the newest version may hold damaged files, so the good ones before it must stay."""
    try:
        return now - datetime.fromtimestamp(HOLD.stat().st_mtime) < HOLD_FOR
    except OSError:
        return False


def protect(now=None):
    """Keep every earlier version from now on, and one of this moment. Returns False if there is nothing to protect."""
    now = now or datetime.now()
    if not HOME.is_dir():
        return False
    HOLD.touch()
    newest = names(HOME)
    if not newest or now - when(newest[0]) > timedelta(minutes=1):
        take("/home", HOME, now)
    return True


def release():
    HOLD.unlink(missing_ok=True)


def before_update(now=None):
    """Keep the system as it is now. Returns False if a recent snapshot will do."""
    now = now or datetime.now()
    existing = names(SYSTEM)
    if existing and timedelta(0) <= now - when(existing[0]) < REUSE:
        return False
    take("/", SYSTEM, now)
    for name in names(SYSTEM)[KEEP_SYSTEM:]:
        btrfs("subvolume", "delete", SYSTEM / name)
    return True


def versions(path, folder=HOME, home=Path("/home")):
    """Earlier versions of a file or folder that differ from the one before, newest first."""
    inside, found, last = Path(path).relative_to(home), [], None
    for name in names(folder):
        old = folder / name / inside
        try:
            details = old.lstat()
        except OSError:
            continue
        mark = (details.st_mtime_ns, details.st_size)
        if old.is_dir() or mark != last:
            found.append((when(name), old))
        last = mark
    return found


def restore(old, path):
    """Put an earlier version back. The present one is kept beside it. Returns where, if any."""
    path, kept = Path(path), None
    if path.exists() or path.is_symlink():
        stamp = datetime.now().strftime("%d %b %H.%M.%S")
        kept = path.with_name(f"{path.stem} (before going back, {stamp}){path.suffix}")
        path.rename(kept)
    path.parent.mkdir(parents=True, exist_ok=True)
    if Path(old).is_dir():
        shutil.copytree(old, path, symlinks=True)
    else:
        shutil.copy2(old, path, follow_symlinks=False)
    return kept
