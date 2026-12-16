// The parts of the Cys desktop that GNOME has no setting for.
import AccountsService from 'gi://AccountsService';
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GnomeDesktop from 'gi://GnomeDesktop';
import Pango from 'gi://Pango';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as SystemActions from 'resource:///org/gnome/shell/misc/systemActions.js';
import * as UserWidget from 'resource:///org/gnome/shell/ui/userWidget.js';

const LOGO = '/usr/share/icons/hicolor/scalable/apps/cys.svg';
const LAB = '/run/cys/virus-lab-on';
const TIME = '%H:%M';
const DATE = '%a, %b %-d, %Y';
const VERTICAL = Clutter.Orientation.VERTICAL;
const MIDDLE = Clutter.ActorAlign.CENTER;

function logo(size) {
    return new St.Icon({
        gicon: Gio.icon_new_for_string(LOGO), icon_size: size, y_align: MIDDLE,
    });
}

export default class CysDesktop extends Extension {
    enable() {
        this._undo = [];
        this._labels = [];
        this._wallClock = new GnomeDesktop.WallClock();
        this._connect(this._wallClock, 'notify::clock', () => this._updateTime());

        this._addDesktopClock();
        this._addTaskbarClock();
        this._addSeparators();
        this._updateTime();
        // Quick settings are filled in after the desktop starts.
        this._idle = GLib.idle_add(GLib.PRIORITY_LOW, () => {
            this._idle = 0;
            this._styleQuickSettings();
            return GLib.SOURCE_REMOVE;
        });
    }

    disable() {
        if (this._idle)
            GLib.source_remove(this._idle);
        this._idle = 0;
        this._undo.reverse().forEach(undo => undo());
        this._undo = null;
        this._labels = null;
        this._wallClock = null;
    }

    _connect(object, signal, callback) {
        const id = object.connect(signal, callback);
        this._undo.push(() => object.disconnect(id));
    }

    _updateTime() {
        const now = GLib.DateTime.new_now_local();
        this._labels.forEach(([label, format]) => label.set_text(now.format(format)));
        this._taskbarClock?.clutter_text.set_markup(
            `<span weight="600">${now.format(TIME)}</span>\n<span size="88%">${now.format(DATE)}</span>`);
    }

    _label(format, styleClass) {
        const label = new St.Label({style_class: styleClass, x_align: MIDDLE, y_align: MIDDLE});
        this._labels.push([label, format]);
        return label;
    }

    // The large clock and logo in the corner of the wallpaper, behind all windows.
    _addDesktopClock() {
        const box = new St.BoxLayout({style_class: 'cys-desktop-clock', reactive: false});
        const text = new St.BoxLayout({orientation: VERTICAL, y_align: MIDDLE});
        text.add_child(this._label(TIME, 'cys-desktop-time'));
        text.add_child(this._label(DATE, 'cys-desktop-date'));
        if (GLib.file_test(LAB, GLib.FileTest.EXISTS)) {
            text.add_child(new St.Label({
                text: 'VIRUS LAB: protections off', style_class: 'cys-lab-badge', x_align: MIDDLE,
            }));
        }
        box.add_child(text);
        box.add_child(new St.Widget({style_class: 'cys-desktop-line', y_expand: true}));
        box.add_child(logo(84));
        Main.layoutManager._backgroundGroup.add_child(box);

        const place = () => {
            const monitor = Main.layoutManager.primaryMonitor;
            if (!monitor)
                return;
            // On small screens it would sit under messages and icons.
            box.visible = monitor.width >= 1100;
            box.set_position(monitor.x + monitor.width - box.width - 36, monitor.y + 30);
        };
        this._connect(box, 'notify::width', place);
        this._connect(Main.layoutManager, 'monitors-changed', place);
        // GNOME rebuilds the wallpaper when it changes. Stay in front of it.
        this._connect(Main.layoutManager._backgroundGroup, 'child-added', (group, child) => {
            if (child !== box)
                group.set_child_above_sibling(box, null);
        });
        this._undo.push(() => box.destroy());
        place();
    }

    // Time above date, in place of GNOME's single line.
    _addTaskbarClock() {
        const original = Main.panel.statusArea.dateMenu?._clockDisplay;
        if (!original)
            return;
        // One label with two lines. The taskbar lays out separate labels side by side.
        const text = new St.Label({style_class: 'cys-taskbar-clock', y_align: MIDDLE});
        text.clutter_text.line_alignment = Pango.Alignment.CENTER;
        this._taskbarClock = text;
        original.get_parent().insert_child_above(text, original);
        original.hide();
        this._undo.push(() => {
            this._taskbarClock = null;
            text.destroy();
            original.show();
        });
    }

    // Thin lines after the start button and after the open apps.
    _addSeparators() {
        for (const box of [Main.panel._leftBox, Main.panel._centerBox]) {
            const line = new St.Widget({style_class: 'cys-separator', y_align: MIDDLE});
            box.add_child(line);
            // Keep the line last when the start button arrives after it.
            this._connect(box, 'child-added', (_box, child) => {
                if (child !== line)
                    box.set_child_above_sibling(line, null);
            });
            this._undo.push(() => line.destroy());
        }
    }

    // Who is signed in at the top, and plain-language actions at the bottom.
    _styleQuickSettings() {
        const quickSettings = Main.panel.statusArea.quickSettings;
        const menu = quickSettings?.menu;
        if (!menu)
            return;

        const user = AccountsService.UserManager.get_default().get_user(GLib.get_user_name());
        const header = new St.BoxLayout({style_class: 'cys-user', x_expand: true});
        const avatar = new UserWidget.Avatar(user, {iconSize: 52});
        const name = new St.Label({style_class: 'cys-user-name'});
        const status = new St.Label({style_class: 'cys-user-status'});
        const text = new St.BoxLayout({orientation: VERTICAL, y_align: MIDDLE});
        text.add_child(name);
        text.add_child(status);
        header.add_child(avatar);
        header.add_child(text);

        const updateUser = () => {
            name.set_text(user.get_real_name() || GLib.get_user_name());
            avatar.update();
        };
        this._connect(user, 'notify::is-loaded', updateUser);
        this._connect(user, 'changed', updateUser);
        updateUser();

        const network = Gio.NetworkMonitor.get_default();
        const updateNetwork = () => {
            const online = network.network_available;
            status.set_text(online ? '●  Online' : '●  Offline');
            status.set_style_class_name(online ? 'cys-user-status' : 'cys-user-status offline');
        };
        this._connect(network, 'network-changed', updateNetwork);
        updateNetwork();

        const actions = SystemActions.getDefault();
        const rows = new St.BoxLayout({orientation: VERTICAL, style_class: 'cys-actions', x_expand: true});
        for (const [label, icon, run] of [
            ['Settings', 'emblem-system-symbolic', () =>
                Gio.DesktopAppInfo.new('org.gnome.Settings.desktop')?.launch([], global.create_app_launch_context(0, -1))],
            ['Lock Screen', 'system-lock-screen-symbolic', () => actions.activateLockScreen()],
            ['Power Off / Restart', 'system-shutdown-symbolic', () => actions.activatePowerOff()],
        ]) {
            const content = new St.BoxLayout({x_expand: true});
            content.add_child(new St.Icon({icon_name: icon, icon_size: 18, y_align: MIDDLE}));
            content.add_child(new St.Label({text: label, x_expand: true, y_align: MIDDLE, style_class: 'cys-action-label'}));
            content.add_child(new St.Icon({icon_name: 'go-next-symbolic', icon_size: 14, y_align: MIDDLE}));
            const row = new St.Button({child: content, style_class: 'cys-action', can_focus: true, x_expand: true, accessible_name: label});
            row.connect('clicked', () => {
                menu.close();
                run();
            });
            rows.add_child(row);
        }

        const first = menu._grid.get_first_child();
        menu.addItem(header, 2);
        menu.addItem(rows, 2);
        if (first)
            menu._grid.set_child_below_sibling(header, first);

        // The rows above replace GNOME's unlabelled buttons.
        const stock = quickSettings._system?.quickSettingsItems?.[0];
        stock?.hide();
        this._undo.push(() => {
            stock?.show();
            header.destroy();
            rows.destroy();
        });
    }
}
