# SPDX-License-Identifier: GPL-2.0-or-later

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from gi.repository import Gio, GLib, Gtk


@dataclass
class MenuItemSpec:
    """A declarative context-menu entry for SongsMenu's ``items=``.

    ``callback`` is invoked with the toplevel window (or ``None``) as its
    only argument when the entry is activated.
    """

    label: str
    callback: Callable[[Gtk.Window | None], None]
    enabled: bool = True
    accel: str | None = None


class ActionMenu(Gtk.PopoverMenu):
    """A popover menu made of sections, whose items run callbacks"""

    _PREFIX = "menu"

    def __init__(self) -> None:
        super().__init__(has_arrow=False)
        self.set_flags(Gtk.PopoverMenuFlags.NESTED)
        self._model = Gio.Menu()
        self._section = Gio.Menu()
        self._model.append_section(None, self._section)
        self.actions = Gio.SimpleActionGroup()
        self.insert_action_group(self._PREFIX, self.actions)
        self.set_menu_model(self._model)

    def add_item(
        self,
        label: str,
        callback: Callable[[], object],
        *,
        enabled: bool = True,
        accel: str | None = None,
        submenu: Gio.Menu | None = None,
    ) -> Gio.SimpleAction:
        """Add an item to the current section, or to `submenu` if given.

        `accel` is only shown, not handled.
        """

        name = f"item-{len(self.actions.list_actions())}"
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", lambda *_args: callback())
        action.set_enabled(enabled)
        self.actions.add_action(action)
        item = accel_menu_item(label, f"{self._PREFIX}.{name}", accel)
        (self._section if submenu is None else submenu).append_item(item)
        return action

    def add_submenu(self, label: str) -> Gio.Menu:
        """Add a submenu to the current section, for passing to `add_item`"""

        submenu = Gio.Menu()
        self._section.append_submenu(label, submenu)
        return submenu

    def append_item(self, item: Gio.MenuItem) -> None:
        """Add an item with its own actions to the current section"""

        self._section.append_item(item)

    def add_separator(self) -> None:
        """Start a new section"""

        self._section = Gio.Menu()
        self._model.append_section(None, self._section)


def accel_menu_item(label: str, action: str, accel: str | None) -> Gio.MenuItem:
    """A menu item showing (but not handling) a keyboard shortcut"""

    item = Gio.MenuItem.new(label, action)
    if accel:
        item.set_attribute_value("accel", GLib.Variant("s", accel))
    return item


def shortcut_controller(
    accels: Mapping[str, str],
    phase: Gtk.PropagationPhase = Gtk.PropagationPhase.BUBBLE,
) -> Gtk.ShortcutController:
    """Window-wide shortcuts for a mapping of detailed action names to accels"""

    controller = Gtk.ShortcutController(
        scope=Gtk.ShortcutScope.GLOBAL, propagation_phase=phase
    )
    for detailed_name, accel in accels.items():
        _ok, name, target = Gio.Action.parse_detailed_name(detailed_name)
        shortcut = Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string(accel), Gtk.NamedAction.new(name)
        )
        shortcut.set_arguments(target)
        controller.add_shortcut(shortcut)
    return controller
