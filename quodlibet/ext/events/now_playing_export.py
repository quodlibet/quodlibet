# Copyright 2026 ferrum.dev
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import json
import os
import tempfile
import time

from gi.repository import GLib, Gtk

import quodlibet
from quodlibet import _, app, qltk
from quodlibet.pattern import Pattern
from quodlibet.plugins import PluginConfigMixin
from quodlibet.plugins.events import EventPlugin
from quodlibet.qltk import Icons
from quodlibet.qltk.entry import UndoEntry, ValidatingEntry
from quodlibet.util import monospace
from quodlibet.util.dprint import print_d, print_w

FORMAT_JSON = "json"
FORMAT_TEXT = "text"

STATE_PLAYING = "playing"
STATE_PAUSED = "paused"
STATE_STOPPED = "stopped"


def default_path():
    return os.path.join(quodlibet.get_user_dir(), "now_playing.json")


def _pattern_is_valid(text):
    try:
        Pattern(text)
    except Exception:
        return False
    return True


REPLACE_ATTEMPTS = 10
REPLACE_RETRY_DELAY = 0.01


def _replace(src, dst):
    """os.replace(), retried for a moment if `dst` is busy.

    On Windows a file can't be replaced while a reader has it open, so a
    reader polling the file makes the replace fail now and then.
    """

    for attempt in range(REPLACE_ATTEMPTS):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == REPLACE_ATTEMPTS - 1:
                raise
            time.sleep(REPLACE_RETRY_DELAY)


def write_atomic(path, data):
    """Writes `data` (str) to `path` so readers never see a partial file.

    The data goes to a temporary file in the same directory which then
    replaces the target. Errors are reported and otherwise ignored.
    """

    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp_path = None, None
    try:
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            prefix=".now_playing.", suffix=".tmp", dir=directory
        )
        with open(fd, "w", encoding="utf-8", newline="\n") as f:
            fd = None
            f.write(data)
        _replace(tmp_path, path)
        tmp_path = None
    except OSError as e:
        print_w(f"Couldn't write {path!r} ({e})")
    finally:
        if fd is not None:
            os.close(fd)
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


class NowPlayingExport(EventPlugin, PluginConfigMixin):
    PLUGIN_ID = "now_playing_export"
    PLUGIN_NAME = _("Now Playing Export")
    PLUGIN_DESC = _(
        "Writes the playback state and current song to a file (JSON or "
        "a text pattern), for use by overlays, streaming software or scripts."
    )
    PLUGIN_ICON = Icons.DOCUMENT_SAVE

    DEFAULT_PATTERN = "<title> - <album>"

    _enabled = False
    _seekable_id = None

    @classmethod
    def get_path(cls):
        path = cls.config_get("path", "").strip()
        return os.path.expanduser(path) if path else default_path()

    @classmethod
    def get_format(cls):
        fmt = cls.config_get("format", FORMAT_JSON)
        return fmt if fmt in (FORMAT_JSON, FORMAT_TEXT) else FORMAT_JSON

    @classmethod
    def get_pattern(cls):
        return cls.config_get("pattern", cls.DEFAULT_PATTERN)

    def _current_state(self, song):
        if song is None:
            return STATE_STOPPED
        return STATE_PAUSED if app.player.paused else STATE_PLAYING

    def _render(self, state, song, position):
        if self.get_format() == FORMAT_TEXT:
            if song is None or state == STATE_STOPPED:
                return ""
            try:
                return Pattern(self.get_pattern()).format(song)
            except Exception as e:
                print_w(f"Invalid pattern {self.get_pattern()!r} ({e})")
                return ""

        info = {
            "state": state,
            "title": "",
            "album": "",
            "artist": "",
            "position": 0.0,
            "duration": 0.0,
            "timestamp": round(time.time(), 3),
            # False only in the last write, when the plugin is being disabled:
            # readers can tell "plugin off" from "playback stopped".
            "enabled": self._enabled,
        }
        if song is not None and state != STATE_STOPPED:
            info.update(
                {
                    "title": song.comma("title"),
                    "album": song.comma("album"),
                    "artist": song.comma("artist"),
                    "position": round(max(position, 0) / 1000.0, 3),
                    "duration": float(song.get("~#length", 0) or 0),
                }
            )
        return json.dumps(info, ensure_ascii=False, indent=2) + "\n"

    def _write(self, state=None, song=None, position=None):
        """Writes the given state; anything missing is taken from the player"""

        if song is None and state != STATE_STOPPED:
            song = app.player.song
        if state is None:
            state = self._current_state(song)
        if position is None:
            position = app.player.get_position() if song is not None else 0
        print_d(f"Exporting state {state!r}")
        write_atomic(self.get_path(), self._render(state, song, position))

    def _rewrite(self):
        """Rewrites the file after a settings change, if the plugin is on"""

        if self._enabled:
            self._write()

    def enabled(self):
        self._enabled = True
        # Stop tears down the playback pipeline, which flips "seekable" to
        # False, also when the player was already paused (no "paused" signal).
        self._seekable_id = app.player.connect(
            "notify::seekable", lambda *args: GLib.idle_add(self._check_stopped)
        )
        self._write()

    def disabled(self):
        if self._seekable_id is not None:
            app.player.disconnect(self._seekable_id)
            self._seekable_id = None
        self._enabled = False
        self._write(STATE_STOPPED)

    # No plugin_on_song_ended(): its "stopped" flag is also set when the user
    # skips to another song, and "song-started" always follows (with None at
    # the end of the playlist). On quit the plugin gets disabled(), which
    # writes "stopped".

    def plugin_on_song_started(self, song):
        if song is None:
            self._write(STATE_STOPPED)
        else:
            self._write(song=song, position=0)

    def plugin_on_paused(self):
        self._write(STATE_PAUSED)
        # Stop is "pause + seek to 0" and emits no signal of its own, so also
        # check right after the pause whether the player was actually stopped.
        GLib.idle_add(self._check_stopped)

    def _check_stopped(self):
        if not self._enabled:
            # Queued before the plugin was disabled
            return False
        player = app.player
        if (
            player.paused
            and player.song is not None
            and not player.seekable
            and player.get_position() == 0
        ):
            self._write(STATE_STOPPED)
        return False

    def plugin_on_unpaused(self):
        self._write(STATE_PLAYING)

    def plugin_on_seek(self, song, msec):
        self._write(song=song, position=msec)

    def PluginPreferences(self, parent):
        def path_changed(entry):
            self.config_set("path", entry.get_text().strip())

        def format_changed(button, fmt):
            if button.get_active():
                self.config_set("format", fmt)
                pattern_entry.set_sensitive(fmt == FORMAT_TEXT)
                self._rewrite()

        def pattern_changed(entry):
            text = entry.get_text()
            if _pattern_is_valid(text):
                self.config_set("pattern", text)
                if self.get_format() == FORMAT_TEXT:
                    self._rewrite()

        table = Gtk.Table(n_rows=3, n_columns=2)
        table.set_col_spacings(6)
        table.set_row_spacings(6)

        path_entry = UndoEntry()
        path_entry.set_text(self.get_path())
        path_entry.connect("changed", path_changed)
        path_entry.set_tooltip_text(_("Default: %s") % default_path())

        json_radio = Gtk.RadioButton(label=_("JSON"))
        text_radio = Gtk.RadioButton(label=_("Text pattern"), group=json_radio)
        format_box = Gtk.HBox(spacing=12)
        format_box.pack_start(json_radio, False, True, 0)
        format_box.pack_start(text_radio, False, True, 0)

        pattern_entry = ValidatingEntry(validator=_pattern_is_valid)
        pattern_entry.set_text(self.get_pattern())
        pattern_entry.connect("changed", pattern_changed)
        pattern_entry.set_tooltip_markup(
            _("Accepts QL Patterns e.g. %s") % monospace("<~artist~title>")
        )

        is_text = self.get_format() == FORMAT_TEXT
        text_radio.set_active(is_text)
        json_radio.set_active(not is_text)
        pattern_entry.set_sensitive(is_text)
        json_radio.connect("toggled", format_changed, FORMAT_JSON)
        text_radio.connect("toggled", format_changed, FORMAT_TEXT)

        rows = [
            (_("_File:"), path_entry),
            (_("Format:"), format_box),
            (_("_Pattern:"), pattern_entry),
        ]
        for i, (text, widget) in enumerate(rows):
            label = Gtk.Label(label=text, use_underline=True)
            label.set_alignment(0.0, 0.5)
            label.set_mnemonic_widget(widget)
            table.attach(label, 0, 1, i, i + 1, xoptions=Gtk.AttachOptions.FILL)
            table.attach(widget, 1, 2, i, i + 1)

        return qltk.Frame(_("Output"), child=table)
