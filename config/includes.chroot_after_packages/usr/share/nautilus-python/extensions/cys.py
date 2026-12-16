"""Adds the Cys entries to the right-click menu in Files."""
import os
import subprocess

from gi.repository import GObject, Nautilus


class CysMenu(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, *arguments):
        files = arguments[-1]
        path = files[0].get_location().get_path() if len(files) == 1 else None
        if not path:
            return []
        items = []
        if os.path.isdir("/.snapshots/home") and path.startswith("/home/"):
            items.append(("CysMenu::Back", "Bring Back an Earlier Version…", "cys-time-machine"))
        if os.path.exists("/run/cys/virus-lab-on") and not files[0].is_directory():
            items.append(("CysMenu::Test", "Test in the Virus Lab…", "cys-virus-lab"))
        menu = []
        for name, label, program in items:
            item = Nautilus.MenuItem(name=name, label=label)
            item.connect("activate", lambda _item, program=program: subprocess.Popen([program, path]))
            menu.append(item)
        return menu
