"""The few pieces every Cys window is made of."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402


def column(spacing=18):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, margin_top=24, margin_bottom=24, margin_start=12,
                   margin_end=12)


def text(words, *styles):
    return Gtk.Label(label=words, wrap=True, justify=Gtk.Justification.CENTER, css_classes=list(styles))


def button(label, action, *styles, pill=True):
    widget = Gtk.Button(label=label, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER,
                        css_classes=[*(["pill"] if pill else []), *styles])
    widget.connect("clicked", lambda *_: action())
    return widget


def row(title, subtitle="", icon=None, end=None, styles=()):
    made = Adw.ActionRow(title=GLib.markup_escape_text(title), subtitle=GLib.markup_escape_text(subtitle))
    if icon:
        made.add_prefix(Gtk.Image(icon_name=icon, css_classes=list(styles)))
    if end:
        made.add_suffix(end)
    return made


def group(title="", rows=(), description=""):
    made = Adw.PreferencesGroup(title=GLib.markup_escape_text(title), description=GLib.markup_escape_text(description))
    for item in rows:
        made.add(item)
    return made


def page(title, child):
    view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=Adw.Clamp(child=child, maximum_size=620), vexpand=True))
    view.add_top_bar(Adw.HeaderBar())
    return Adw.NavigationPage(title=title, child=view)


def run(command, done=None):
    """Run a command without waiting. done gets whether it worked, and what it printed."""
    process = Gio.Subprocess.new(list(map(str, command)), Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)

    def finished(process, result):
        _ok, said, _ = process.communicate_utf8_finish(result)
        if done:
            done(process.get_successful(), said or "")
    process.communicate_utf8_async(None, None, finished)


def open_app(name):
    app = Gio.DesktopAppInfo.new(name)
    if app:
        app.launch([], None)


def window(identity, title, build, width=640, height=640):
    """Show one window. build gets the window and a navigation view to put pages in."""
    app = Adw.Application(application_id=identity)

    def activate(app):
        if app.get_active_window():
            app.get_active_window().present()
            return
        made = Adw.ApplicationWindow(application=app, title=title, default_width=width, default_height=height)
        pages, toasts = Adw.NavigationView(), Adw.ToastOverlay()
        toasts.set_child(pages)
        made.set_content(toasts)
        made.say = lambda words: toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(words)))
        build(made, pages)
        made.present()
    app.connect("activate", activate)
    return app.run([])
