"""The decoy alarm, against the real kernel where the tests are allowed to use it."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "config/includes.chroot_after_packages/usr/lib/cys"))
from cys import decoys, watch  # noqa: E402


@pytest.fixture
def watcher(tmp_path):
    home = tmp_path / "home"
    (home / "Documents").mkdir(parents=True)
    decoys.plant(home)
    protected = []
    try:
        watching = watch.Watcher([(os.getuid(), home)], tmp_path / "alarms", lambda: protected.append(True))
    except OSError:
        pytest.skip("this computer does not allow fanotify")
    watching.mark()
    over = threading.Event()
    thread = threading.Thread(target=watching.run, args=(over.is_set,), daemon=True)
    thread.start()
    yield watching, home, tmp_path / "alarms", protected
    over.set()
    thread.join(5)


def wait_for(test, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(.05)
    return False


def state(pid):
    return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0]


def test_a_thief_is_frozen_and_gets_nothing(watcher, tmp_path):
    _watching, home, alarms, protected = watcher
    stolen = tmp_path / "stolen"
    script = tmp_path / "thief.py"
    script.write_text(f"open({str(stolen)!r}, 'w').write(open({str(home / '.ssh/id_rsa_old')!r}).read())")
    thief = subprocess.Popen([sys.executable, str(script)], stderr=subprocess.DEVNULL)
    assert wait_for(lambda: list(alarms.glob("*.json")))
    alarm = json.loads(next(alarms.glob("*.json")).read_text())
    assert (alarm["program"], alarm["kind"]) == ("thief.py", "SSH keys")
    assert wait_for(lambda: state(thief.pid) == "T") and protected
    (alarms / f"{alarm['id']}.stop").touch()
    assert thief.wait(10) == -9
    assert not stolen.exists() or stolen.read_text() == ""
    assert wait_for(lambda: not list(alarms.glob("*.json")))


def test_it_was_me(watcher):
    _watching, home, alarms, _ = watcher
    wanted = home / "Documents/.0-accounts.csv"
    reader = subprocess.Popen(["cat", str(wanted)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert wait_for(lambda: list(alarms.glob("*.json")))
    (alarms / f"{next(alarms.glob('*.json')).stem}.continue").touch()
    reader.communicate(timeout=10)
    assert reader.returncode == 1  # the first try was refused
    assert subprocess.run(["cat", str(wanted)], capture_output=True, timeout=10).stdout.startswith(b"site,")


def test_other_files_are_left_alone(watcher):
    _watching, home, alarms, _ = watcher
    (home / "Documents/letter.txt").write_text("hello")
    assert subprocess.run(["cat", str(home / "Documents/letter.txt")], capture_output=True, timeout=10).stdout == b"hello"
    assert not list(alarms.glob("*.json"))


def test_the_script_behind_a_small_tool_is_named(watcher, tmp_path):
    _watching, home, alarms, _ = watcher
    script = tmp_path / "collect-keys.sh"
    script.write_text(f"cat {home / '.aws/credentials'}; true")
    thief = subprocess.Popen(["bash", str(script)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert wait_for(lambda: list(alarms.glob("*.json")))
    alarm = json.loads(next(alarms.glob("*.json")).read_text())
    assert (alarm["program"], alarm["kind"]) == ("collect-keys.sh (using cat)", "account keys")
    (alarms / f"{alarm['id']}.stop").touch()
    thief.wait(10)
