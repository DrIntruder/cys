"""Checks on Undo an App."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "config/includes.chroot_after_packages/usr/lib/cys"))
from cys import undo  # noqa: E402

LOG = """
Start-Date: 2026-12-10  08:00:00
Commandline: apt-get install gnome-core
Install: gnome-core:amd64 (1:48), libx:amd64 (1, automatic)
End-Date: 2026-12-10  08:05:00

Start-Date: 2026-12-16  12:00:00
Commandline: apt install cowsay
Requested-By: harry (1000)
Install: cowsay:all (3.03+dfsg2-8), libtext-charwidth-perl:amd64 (0.04-11+b4, automatic)
End-Date: 2026-12-16  12:00:05

Start-Date: 2026-12-16  13:00:00
Commandline: packagekit role='install-packages'
Install: htop:amd64 (3.4.1-5)
End-Date: 2026-12-16  13:00:05

Start-Date: 2026-12-16  14:00:00
Commandline: apt upgrade
Requested-By: harry (1000)
Upgrade: bash:amd64 (5.2.37-1, 5.2.37-2)
End-Date: 2026-12-16  14:00:05
"""


def test_only_apps_a_person_added_are_offered(tmp_path):
    (tmp_path / "history.log").write_text(LOG)
    found = undo.apps(tmp_path, present={"gnome-core", "cowsay", "libtext-charwidth-perl", "htop", "bash"})
    assert [app["asked"] for app in found] == [["htop"], ["cowsay"]]
    assert found[1]["brought"] == ["libtext-charwidth-perl"]
    assert undo.apps(tmp_path, present={"bash"}) == []


def test_an_app_others_need_is_not_removed(monkeypatch):
    answers = {("lib",): {"lib", "game"}, ("tool",): {"tool"}, ("--autoremove", "tool"): {"tool", "helper", "unrelated"},
               ("helper", "tool"): {"helper", "tool"}}
    monkeypatch.setattr(undo, "simulate", lambda *words: answers.get(words))
    assert undo.plan(["lib"], []) == (None, "Other apps need it: game.")
    assert undo.plan(["tool"], ["helper", "kept"]) == (["helper", "tool"], None)


def test_permissions_in_plain_words():
    said = undo.abilities("[Context]\nshared=network;ipc;\nsockets=x11;wayland;pulseaudio;\ndevices=dri;\nfilesystems=xdg-download;home;\n")
    assert said == ["Can open and change all your files", "Can play sound and use your microphone",
                    "Can see what you type in some older apps", "Can use the internet"]
    assert undo.abilities("[Context]\nsockets=wayland;\n") == ["Cannot use the internet or open your files by itself"]
