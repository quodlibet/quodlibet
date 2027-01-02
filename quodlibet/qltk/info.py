# Copyright 2004-2005 Joe Wreschnig, Michael Urman, Iñigo Serna
#           2011-2020 Nick Boultbee
#           2014 Christoph Reiter
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import os

from gi.repository import Gdk, Gio, Gtk, Pango

from quodlibet import _

from quodlibet import print_w
from quodlibet import qltk
from quodlibet.qltk.actionmenu import MenuItemSpec
from quodlibet.qltk.songsmenu import SongsMenu
from quodlibet.qltk.x import Align
from quodlibet.util import connect_destroy

from quodlibet.pattern import XMLFromMarkupPattern
from quodlibet.qltk.textedit import PatternEdit


class SongInfo(Gtk.Box):
    """A widget for showing information about the currently playing song.

    Provides a way to change the display pattern for formatting the
    song information and a song context menu.
    """

    _FORMAT_VARS = {
        # Translators: As in "by Artist Name"  # noqa
        "people": _("by %s") % "<~people>",
        "disc": _("Disc %s") % "<discnumber>",
        "track": _("Track %s") % "<tracknumber>",
    }

    _pattern = """\
[span weight='bold' size='large']<title>[/span]\
<~length| (<~length>)><version|
[small][b]<version>[/b][/small]><~people|
{people}><album|
[b]<album>[/b]<discnumber| - {disc}>\
<discsubtitle| - [b]<discsubtitle>[/b]><tracknumber| - {track}>>""".format(
        **_FORMAT_VARS
    )

    _not_playing = "<span size='xx-large'>{}</span>".format(_("Not playing"))

    def __init__(self, library, player, pattern_filename):
        super().__init__()
        self._pattern_filename = pattern_filename
        align = Align(halign=Gtk.Align.START, valign=Gtk.Align.START)
        label = Gtk.Label()
        # Pango 1.57 mis-maps font-size attributes whenever it ellipsizes
        # mixed-size markup, mangling the now-playing text; wrap instead.
        label.set_wrap(True)
        label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        label.set_selectable(True)
        align.append(label)
        # GTK4: set_alignment removed - use xalign/yalign properties
        label.set_xalign(0.0)
        label.set_yalign(0.0)
        self._label = label
        self._library = library
        self._player = player
        self._menu = None
        connect_destroy(library, "changed", self._on_library_changed, player)
        connect_destroy(player, "song-started", self._on_song_started)

        click = Gtk.GestureClick()
        click.set_button(Gdk.BUTTON_SECONDARY)
        click.connect("pressed", self._on_secondary_click)
        self.add_controller(click)

        # Before the label shows its own menu
        label_click = Gtk.GestureClick(
            button=Gdk.BUTTON_SECONDARY,
            propagation_phase=Gtk.PropagationPhase.CAPTURE,
        )
        label_click.connect("pressed", self._on_label_secondary_click)
        label.add_controller(label_click)

        key = Gtk.EventControllerKey()
        key.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key)

        try:
            with open(self._pattern_filename, "rb") as h:
                self._pattern = h.read().strip().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            pass

        self._compiled = XMLFromMarkupPattern(self._pattern)
        self.append(align)

    def _on_key_pressed(self, controller, keyval, keycode, state):
        if qltk.is_accel_pressed(keyval, state, "space"):
            self._player.playpause()
            return True
        return False

    def _on_secondary_click(self, gesture, n_press, x, y):
        qltk.popup_menu_at(self._new_menu(), self, x, y)

    def _on_label_secondary_click(self, gesture, n_press, x, y):
        menu = self._new_menu()
        has_selection = self._label.get_selection_bounds()[0]
        if not has_selection:
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)
            qltk.popup_menu_at(menu, self._label, x, y, parent=self)
            return

        # Let the label show its menu for the selected text, with ours inside
        extra = Gio.Menu()
        if self._player.song:
            extra.append_submenu(_("Current _Song"), menu.get_menu_model())
        self._label.insert_action_group("songs", menu.action_group)
        self._label.set_extra_menu(extra)

    def _new_menu(self):
        if self._menu is not None:
            self._menu.unparent()
        self._menu = self._get_menu(self._player, self._library)
        self._menu.set_parent(self)
        return self._menu

    def _get_menu(self, player, library):
        edit_display = MenuItemSpec(
            _("_Edit Display…"), lambda parent: self._on_edit_display(player)
        )
        songs = [player.song] if player.song else []
        return SongsMenu(
            library,
            songs,
            remove=False,
            delete=True,
            accels=False,
            items=[[edit_display]],
        )

    def _on_edit_display(self, player):
        editor = PatternEdit(
            self, SongInfo._pattern, alternative_markup=True, links=True
        )
        editor.text = self._pattern
        editor.apply.connect("clicked", self._on_set_pattern, editor, player)
        editor.show()

    def _on_set_pattern(self, button, edit, player):
        self._pattern = edit.text.rstrip()
        if self._pattern == SongInfo._pattern:
            try:
                os.unlink(self._pattern_filename)
            except OSError:
                pass
        else:
            try:
                with open(self._pattern_filename, "wb") as h:
                    h.write(self._pattern.encode("utf-8") + b"\n")
            except OSError as e:
                print_w(f"Couldn't save display pattern '{self._pattern}' ({e})")
        self._compiled = XMLFromMarkupPattern(self._pattern)
        self._update_info(player)

    def _on_library_changed(self, library, songs, player):
        if player.info in songs:
            self._update_info(player)

    def _on_song_started(self, player, song):
        self._update_info(player)

    def _update_info(self, player, _last={}):  # noqa
        text = (
            self._not_playing if player.info is None else self._compiled % player.info
        )

        # some radio streams update way too often and updating the label
        # destroys the text selection
        if text not in _last:
            self._label.set_markup(text)
            _last.clear()
            _last[text] = True
