"""Refuse new USB devices while nobody is signed in.

GNOME does this while the screen is locked, but not at the sign-in screen. This
service covers that time and steps aside as soon as somebody is signed in.
"""
import re

ALLOW, BLOCK, INSERTED = 0, 1, 1
GUARD, DEVICES = "org.usbguard1", "org.usbguard.Devices1"
LOGIND, SEAT = "org.freedesktop.login1", "/org/freedesktop/login1/seat/seat0"
POLICY = "InsertedDevicePolicy"


def harmless(rule):
    """Keyboards, mice and hubs are let in, or a broken keyboard would lock people out. So is what is built in."""
    if 'with-connect-type "hardwired"' in rule:
        return True
    found = re.search(r"with-interface (?:\{([^}]*)\}|(\S+))", rule)
    kinds = (found[1] or found[2]).split() if found else []
    return bool(kinds) and all(kind.startswith(("03:", "09:")) for kind in kinds)


def guarded(kind, locked):
    """Should this service refuse devices? kind is the class of the session on the screen."""
    return not kind.startswith("user") or locked


class Door:
    """The moving parts, apart from D-Bus so that they can be tested."""

    def __init__(self, policy, allow):
        self.policy, self.allow, self.closed = policy, allow, None

    def session(self, kind, locked):
        closed = guarded(kind, locked)
        if closed == self.closed:
            return
        self.closed = closed
        # A locked desktop is GNOME's, which opens again when it is unlocked.
        self.policy("block" if closed else "apply-policy")

    def changed(self, name, value):
        """GNOME sets its own policy as somebody signs out, which may come after ours."""
        if name == POLICY and self.closed and value != "block":
            self.policy("block")

    def plugged(self, number, event, target, rule):
        if self.closed and event == INSERTED and target == BLOCK and harmless(rule):
            self.allow(number)


def main():
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)

    def call(name, path, interface, method, arguments, wait=True):
        options = (name, path, interface, method, arguments, None, Gio.DBusCallFlags.NONE, 10_000, None)
        return bus.call_sync(*options).unpack() if wait else bus.call(*options)

    def about(path, interface, name):
        return call(LOGIND, path, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (interface, name)))[0]

    door = Door(
        lambda value: call(GUARD, "/org/usbguard1", GUARD, "setParameter", GLib.Variant("(ss)", (POLICY, value))),
        lambda number: call(GUARD, "/org/usbguard1/Devices", DEVICES, "applyDevicePolicy",
                            GLib.Variant("(uub)", (number, ALLOW, False))))

    def look(*_):
        try:
            _name, path = about(SEAT, "org.freedesktop.login1.Seat", "ActiveSession")
            session = (path, "org.freedesktop.login1.Session")
            kind, locked = (about(*session, "Class"), about(*session, "LockedHint")) if path != "/" else ("", False)
        except GLib.Error:
            kind, locked = "", False  # it ended while we looked
        door.session(kind, locked)

    def hear(sender, interface, member, path, handler):
        bus.signal_subscribe(sender, interface, member, path, None, Gio.DBusSignalFlags.NONE,
                             lambda _bus, _sender, _path, _interface, _member, words: handler(*words.unpack()))

    hear(GUARD, GUARD, "PropertyParameterChanged", None, lambda name, _old, new, *_: door.changed(name, new))
    hear(GUARD, DEVICES, "DevicePresenceChanged", None, lambda number, event, target, rule, *_: door.plugged(number, event, target, rule))
    hear(LOGIND, "org.freedesktop.DBus.Properties", "PropertiesChanged", SEAT, look)
    look()
    GLib.MainLoop().run()
