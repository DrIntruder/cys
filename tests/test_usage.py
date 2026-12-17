"""Checks on the weekly safety report."""
import json
import sys
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "config/includes.chroot_after_packages/usr/lib/cys"))
from cys import usage  # noqa: E402


def stream(name, state="running", **more):
    return {"info": {"state": state, "props": {"media.class": "Stream/Input/Audio", "application.name": name, **more}}}


def test_only_real_recording_counts():
    dump = json.dumps([stream("Firefox"), stream("Meter", **{"stream.monitor": True}), stream("Idle", "suspended"),
                       stream("gnome-shell"), {"info": None}])
    assert usage.listening(dump) == {"Firefox"}
    assert usage.listening("broken") == set()


def test_camera_apps_that_go_through_the_desktop_count():
    def part(number, **details):
        return {"id": number, "type": "PipeWire:Interface:Node", "info": {"state": "running", "props": details}}

    def link(source, app, state="active"):
        return {"id": 90 + app, "type": "PipeWire:Interface:Link",
                "info": {"state": state, "output-node-id": source, "input-node-id": app, "props": {}}}
    dump = json.dumps([
        part(1, **{"media.class": "Video/Source", "media.role": "Camera", "device.api": "v4l2"}),
        part(2, **{"media.class": "Video/Source"}),  # a shared screen
        {"id": 3, "type": "PipeWire:Interface:Client", "info": {"props": {"application.name": "snapshot"}}},
        part(4, **{"client.id": 3}), part(5, **{"application.name": "Recorder"}), part(6, **{"application.name": "Waiting"}),
        link(1, 4), link(2, 5), link(1, 6, "init")])
    assert usage.filming(dump) == {"snapshot"}
    assert usage.filming("broken") == set()


def test_only_other_computers_count_as_internet():
    said = """0 0 10.0.2.15:4000 93.184.216.34:443 users:(("firefox-esr",pid=10,fd=50))
0 0 127.0.0.1:4001 127.0.0.1:3000 users:(("curl",pid=11,fd=5))
0 0 10.0.2.15:4002 93.184.216.34:443"""
    assert usage.online(said) == {"firefox-esr"}


def test_a_week_is_added_up_and_old_days_go():
    days = usage.add({"2026-11-01": {"camera": {"x": 30}, "microphone": {}, "internet": {}}}, date(2026, 12, 16),
                     {"camera": {"Cheese"}, "microphone": set(), "internet": {"a", "b"}})
    assert "2026-11-01" not in days
    usage.add(days, date(2026, 12, 16), {"camera": {"Cheese"}, "microphone": set(), "internet": set()})
    assert usage.week(days, date(2026, 12, 17))["camera"] == [("Cheese", 60)]
    assert usage.week(days, date(2026, 12, 25))["camera"] == []
    assert [usage.spoken(n) for n in (30, 600, 3600, 9000)] == ["about a minute", "about 10 minutes", "about an hour", "about 2 hours"]


def test_system_logs_are_counted():
    usb = "x target.new='block' y target.old='block'\nx target.new='allow' y target.old='block'\nx target.new='block' y target.old='block'"
    facts = usage.system_facts("[UFW BLOCK] a\n[UFW BLOCK] b", usb, "2026-12-15 10:00:00 upgrade bash:amd64 1 2\n2026-01-01 10:00:00 upgrade old:amd64 1 2",
                               json.dumps({"time": 1797350000, "program": "thief.py"}), 1797400000)
    assert (facts["connections"], facts["usb"], facts["updates"], facts["alarms"]) == (2, 1, 1, ["thief.py"])
