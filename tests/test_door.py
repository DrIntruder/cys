"""New USB devices while nobody is signed in."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "config/includes.chroot_after_packages/usr/lib/cys"))
from cys.door import ALLOW, BLOCK, INSERTED, Door, harmless  # noqa: E402

KEYBOARD = 'block id 0627:0001 serial "" name "Keyboard" via-port "1-2" with-interface 03:01:01 with-connect-type "hotplug"'
STICK = 'block id 46f4:0001 serial "" name "03:01:01" via-port "2-1" with-interface 08:06:50 with-connect-type "hotplug"'
BOTH = 'block id 1:2 name "x" with-interface { 03:01:01 08:06:50 } with-connect-type "hotplug"'
MOUSE = 'block id 1:2 name "x" with-interface { 03:01:01 03:01:02 } with-connect-type "hotplug"'
CAMERA = 'block id 1:2 name "x" with-interface { 0e:01:00 0e:02:00 } with-connect-type "hardwired"'


@pytest.mark.parametrize("rule,answer", [(KEYBOARD, True), (MOUSE, True), (CAMERA, True), (STICK, False), (BOTH, False), ("block id 1:2", False)])
def test_what_is_let_in(rule, answer):
    assert harmless(rule) is answer


def test_the_door_follows_who_is_signed_in():
    policies, allowed = [], []
    door = Door(policies.append, allowed.append)
    door.session("", False)         # starting up
    door.session("greeter", False)
    assert policies == ["block"]
    door.plugged(4, INSERTED, BLOCK, KEYBOARD)
    door.plugged(5, INSERTED, BLOCK, STICK)
    door.plugged(6, INSERTED, ALLOW, KEYBOARD)
    assert allowed == [4]
    door.session("user", True)      # someone else's locked desktop stays shut
    assert policies == ["block"]
    door.session("user", False)
    assert policies == ["block", "apply-policy"]
    door.changed("InsertedDevicePolicy", "apply-policy")
    door.plugged(7, INSERTED, BLOCK, KEYBOARD)
    assert policies == ["block", "apply-policy"] and allowed == [4]  # GNOME decides now
    door.session("greeter", False)
    door.changed("InsertedDevicePolicy", "apply-policy")  # GNOME tidying up late
    door.changed("InsertedDevicePolicy", "block")
    assert policies[2:] == ["block", "block"]
