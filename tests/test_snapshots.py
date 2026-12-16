"""Checks on which earlier versions are kept, found and brought back."""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "config/includes.chroot_after_packages/usr/lib/cys"))
from cys import snapshots  # noqa: E402

NOW = datetime(2026, 12, 16, 12, 30)


def test_old_versions_thin_out():
    hourly = [(NOW - timedelta(hours=n)).strftime(snapshots.STAMP) for n in range(24 * 45)]
    kept = sorted(set(hourly) - set(snapshots.to_delete(hourly, NOW)), reverse=True)
    ages = [NOW - snapshots.when(name) for name in kept]
    assert sum(age < timedelta(days=1) for age in ages) == 24
    assert 6 <= sum(timedelta(days=1) <= age < timedelta(days=7) for age in ages) <= 7
    assert 3 <= sum(age >= timedelta(days=7) for age in ages) <= 5
    assert max(ages) < timedelta(days=31)


def test_the_newest_version_is_never_deleted():
    names = [(NOW - timedelta(minutes=5 * n)).strftime(snapshots.STAMP) for n in range(30)]
    assert names[0] not in snapshots.to_delete(names, NOW)


def snapshot(root, name, files):
    for path, (text, day) in files.items():
        file = root / name / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        os.utime(file, (day, day))


def test_versions_lists_only_real_changes(tmp_path):
    snapshot(tmp_path, "2026-12-16_090000", {"harry/cv.txt": ("one", 1)})
    snapshot(tmp_path, "2026-12-16_100000", {"harry/cv.txt": ("one", 1)})
    snapshot(tmp_path, "2026-12-16_110000", {"harry/cv.txt": ("two!", 2)})
    (tmp_path / "lost+found").mkdir()
    found = snapshots.versions("/home/harry/cv.txt", folder=tmp_path)
    assert [made.hour for made, _ in found] == [11, 10]
    assert snapshots.versions("/home/harry/never.txt", folder=tmp_path) == []


def test_restore_keeps_the_present_file(tmp_path):
    (tmp_path / "old").write_text("before")
    present = tmp_path / "home/cv.txt"
    present.parent.mkdir()
    present.write_text("ruined")
    kept = snapshots.restore(tmp_path / "old", present)
    assert present.read_text() == "before" and kept.read_text() == "ruined"
    assert kept.name.startswith("cv (before going back")
    present.unlink()
    assert snapshots.restore(tmp_path / "old", present) is None
    assert present.read_text() == "before"


def test_an_alarm_stops_tidying(tmp_path, monkeypatch):
    home, hold = tmp_path / "home", tmp_path / "hold"
    home.mkdir()
    now = datetime.now()
    good = (now - timedelta(minutes=20)).strftime(snapshots.STAMP)
    (home / good).mkdir()
    done = []

    def btrfs(*arguments):
        done.append(arguments[1])
        if arguments[1] == "snapshot":
            arguments[-1].mkdir()
        else:
            arguments[-1].rmdir()
    monkeypatch.setattr(snapshots, "HOME", home)
    monkeypatch.setattr(snapshots, "HOLD", hold)
    monkeypatch.setattr(snapshots, "btrfs", btrfs)
    assert snapshots.protect(now)
    snapshots.keep_home(now + timedelta(minutes=2))
    assert (home / good).is_dir() and "delete" not in done
    snapshots.release()
    snapshots.keep_home(now + timedelta(minutes=3))
    assert "delete" in done
