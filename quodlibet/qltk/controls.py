# Copyright 2004-2005 Joe Wreschnig, Michael Urman, Iñigo Serna
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from gi.repository import Gdk, Gio, GLib, Gtk, GObject

from quodlibet import config
from quodlibet import qltk
from quodlibet import _
from quodlibet.util import connect_obj, connect_destroy
from quodlibet.qltk.x import SymbolicIconImage
from quodlibet.qltk.util import GSignals
from quodlibet.qltk.seekbutton import SeekButton
from quodlibet.util.dprint import print_e


class Volume(Gtk.VolumeButton):
    def __init__(self, player):
        super().__init__(use_symbolic=True)

        # https://bugzilla.gnome.org/show_bug.cgi?id=781605
        scales = qltk.find_widgets(self.get_popup(), Gtk.Scale)
        if scales:
            scales[0].props.round_digits = -1

        self.set_adjustment(Gtk.Adjustment.new(0, 0, 1, 0.05, 0.1, 0))

        # GTK4: Popover always available
        popup = self.get_popup()
        if isinstance(popup, Gtk.Popover):
            popup.set_position(Gtk.PositionType.BOTTOM)

        self._id = self.connect("value-changed", self.__volume_changed, player)
        self._id2 = player.connect("notify::volume", self.__volume_notify)
        self._id3 = player.connect("notify::mute", self.__mute_notify)
        self._orig_icon_list = self.props.icons
        player.notify("volume")
        player.notify("mute")

        motion = Gtk.EventControllerMotion()
        motion.connect("enter", lambda *_args: self._refresh(player))
        self.add_controller(motion)

        self._menu = VolumeMenu(player)
        # On release, as a popover opened by the press would close again
        click = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
        click.connect("released", lambda _click, _n, x, y: self._popup_menu(x, y))
        self.add_controller(click)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.__key_pressed)
        self.add_controller(keys)

        middle_click = Gtk.GestureClick(button=Gdk.BUTTON_MIDDLE)
        middle_click.connect("pressed", self.__toggle_mute, player)
        self.add_controller(middle_click)

    def _popup_menu(self, x, y):
        self._menu.update_enabled()
        qltk.popup_menu_at(self._menu, self, x, y, parent=self.get_root())

    def __key_pressed(self, _controller, keyval, _keycode, state):
        if qltk.is_accel_pressed(keyval, state, "Menu", "<Shift>F10"):
            self._popup_menu(self.get_width() / 2, self.get_height())
            return True
        return False

    def __toggle_mute(self, _click, _n_press, _x, _y, player):
        # Ignored if the backend doesn't support muting
        player.mute = not player.mute

    def _refresh(self, player):
        # pulsesink doesn't emit changes when it's paused, but fetching the
        # values works, so don't let the user start from a wrong volume
        self.__volume_notify(player, None)
        self._update_mute(player)

    def __iadd__(self, v):
        self.set_value(self.get_value() + v)
        return self

    def __isub__(self, v):
        self.set_value(self.get_value() - v)
        return self

    def __volume_changed(self, button, volume, player):
        player.handler_block(self._id2)
        player.volume = volume
        player.handler_unblock(self._id2)

    def __volume_notify(self, player, prop):
        self.handler_block(self._id)
        self.set_value(player.volume)
        self.handler_unblock(self._id)

    def __mute_notify(self, player, prop):
        self._update_mute(player)

    def _update_mute(self, player):
        if player.mute:
            # remove all icons except the mute one to show a muted state
            # that is not affected by the volume slider
            self.props.icons = [self._orig_icon_list[0]]
        else:
            self.props.icons = self._orig_icon_list


class VolumeMenu(Gtk.PopoverMenu):
    """Mute and Replay Gain mode. Also applies the saved mode when created."""

    _MODES = {
        "auto": (_("Auto_matic"), None),
        "track": (_("_Track Mode"), ["track"]),
        "album": (_("_Album Mode"), ["album", "track"]),
    }

    def __init__(self, player):
        mode = config.gettext("player", "replaygain_mode", "auto")
        if mode not in self._MODES:
            print_e(f"Invalid replaygain mode: {mode!r}, falling back to automatic")
            mode = "auto"
        self._set_mode(player, mode)

        modes = Gio.Menu()
        for name, (label, _profile) in self._MODES.items():
            modes.append(label, f"volume.replaygain-mode::{name}")
        model = Gio.Menu()
        # Translators: player state, no action
        model.append(_("_Mute"), "volume.mute")
        model.append_submenu(_("_Replay Gain Mode"), modes)
        super().__init__(menu_model=model, flags=Gtk.PopoverMenuFlags.NESTED)

        self._mode_action = Gio.SimpleAction.new_stateful(
            "replaygain-mode", GLib.VariantType.new("s"), GLib.Variant("s", mode)
        )
        self._mode_action.connect("change-state", self._mode_changed, player)
        self.actions = Gio.SimpleActionGroup()
        self.actions.add_action(Gio.PropertyAction.new("mute", player, "mute"))
        self.actions.add_action(self._mode_action)
        self.insert_action_group("volume", self.actions)

    def update_enabled(self):
        self._mode_action.set_enabled(config.getboolean("player", "replaygain"))

    def _mode_changed(self, action, value, player):
        action.set_state(value)
        mode = value.get_string()
        config.settext("player", "replaygain_mode", mode)
        self._set_mode(player, mode)

    def _set_mode(self, player, mode):
        player.replaygain_profiles[0] = self._MODES[mode][1]
        player.reset_replaygain()


class PlayPauseButton(Gtk.Button):
    __gsignals__: GSignals = {
        "toggled": (GObject.SignalFlags.RUN_LAST, None, ()),
    }

    def __init__(self):
        super().__init__()
        self._pause_image = SymbolicIconImage(
            "media-playback-pause", Gtk.IconSize.NORMAL
        )
        self._play_image = SymbolicIconImage(
            "media-playback-start", Gtk.IconSize.NORMAL
        )
        self._set_active(False)
        self.connect("clicked", self._on_clicked)

    def _on_clicked(self, *args):
        self.set_active(not self.get_active())

    def _set_active(self, is_active):
        if is_active:
            self.set_child(self._pause_image)
        else:
            self.set_child(self._play_image)
        self.get_child().show()

        self.emit("toggled")

    def set_active(self, is_active):
        if self.get_active() == is_active:
            return
        config.set("player", "is_playing", is_active)
        self._set_active(is_active)

    def get_active(self):
        return self.get_child() is self._pause_image


class PlayControls(Gtk.Box):
    def __init__(self, player, library):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.add_css_class("linked")

        upper = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)

        prev = Gtk.Button()
        prev.set_child(SymbolicIconImage("media-skip-backward", Gtk.IconSize.NORMAL))
        upper.append(prev)

        play = PlayPauseButton()
        upper.append(play)

        next_ = Gtk.Button()
        next_.set_child(SymbolicIconImage("media-skip-forward", Gtk.IconSize.NORMAL))
        upper.append(next_)

        lower = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)

        self.volume = Volume(player)
        lower.append(self.volume)

        seekbutton = SeekButton(player, library)
        lower.append(seekbutton)

        self.append(upper)
        self.append(lower)

        connect_obj(prev, "clicked", self.__previous, player)
        self._toggle_id = play.connect("toggled", self.__playpause, player)
        # GTK4: Use EventControllerScroll instead of scroll-event signal
        scroll_controller = Gtk.EventControllerScroll.new(
            Gtk.EventControllerScrollFlags.VERTICAL
            | Gtk.EventControllerScrollFlags.HORIZONTAL
        )
        scroll_controller.connect("scroll", self.__scroll, player)
        play.add_controller(scroll_controller)
        connect_obj(next_, "clicked", self.__next, player)
        connect_destroy(player, "song-started", self.__song_started, next_, play)
        connect_destroy(player, "paused", self.__on_set_paused_unpaused, play, False)
        connect_destroy(player, "unpaused", self.__on_set_paused_unpaused, play, True)

    def __on_set_paused_unpaused(self, player, button, state):
        # block to prevent a signal cycle in case the paused signal and state
        # get out of sync (shouldn't happen.. but)
        button.handler_block(self._toggle_id)
        button.set_active(state)
        button.handler_unblock(self._toggle_id)

    def __scroll(self, controller, dx, dy, player):
        # GTK4: EventControllerScroll provides dx, dy deltas
        if dy < 0 or dx < 0:
            player.previous()
        elif dy > 0 or dx > 0:
            player.next()
        return True

    def __song_started(self, player, song, next, play):
        play.set_active(not player.paused)

    def __playpause(self, button, player):
        if button.get_active():
            player.play()
        else:
            player.paused = True

    def __previous(self, player):
        player.previous()

    def __next(self, player):
        player.next()
