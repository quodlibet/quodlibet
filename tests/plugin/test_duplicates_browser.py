# Copyright 2017 Nick Boultbee
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from unittest.mock import patch

from gi.repository import Gtk

from quodlibet import app
from quodlibet import config
from quodlibet.formats import AudioFile
from quodlibet.plugins import PM
from quodlibet.util.songwrapper import SongWrapper
from tests import init_fake_app, destroy_fake_app
from tests.plugin import PluginTestCase


class TDuplicates(PluginTestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = cls.modules["Duplicates"]
        cls.kind = cls.plugins["Duplicates"].cls
        cls.song = AudioFile(
            {"~filename": "/dev/null", "artist": "foo BAR", "title": "no!"}
        )
        cls.song2 = AudioFile(
            {"~filename": "/dev/null", "artist": "föo bár", "title": "no?..."}
        )

    @classmethod
    def tearDownClass(cls):
        del cls.mod
        del cls.kind

    def setUp(self):
        init_fake_app()
        self._turn_all_options_on()
        app.library.songs = [self.song, self.song2, self.song]
        self.plugin = self.kind([self.song], None)

    def _turn_all_options_on(self):
        for name in [
            "REMOVE_WHITESPACE",
            "REMOVE_DIACRITICS",
            "REMOVE_PUNCTUATION",
            "CASE_INSENSITIVE",
        ]:
            # Get the actual values, don't hard-code here (kinda)
            cfg_name = getattr(self.mod.Duplicates, f"_CFG_{name}")
            config.set(PM.CONFIG_SECTION, self.kind._get_config_option(cfg_name), True)

    # TODO: proper logic tests...

    def tearDown(self):
        del self.plugin
        destroy_fake_app()

    def test_starts_up(self):
        sws = [SongWrapper(s) for s in app.library.songs]
        self.plugin.plugin_songs(sws).destroy()

    def _view_with_a_group(self):
        songs = [AudioFile({"~filename": f"/{name}"}) for name in "ab"]
        model = self.mod.DuplicatesTreeModel()
        model.add_group("key", songs)
        view = self.mod.DuplicateSongsView(model)
        view.expand_all()
        view.get_selection().select_all()
        return view, songs

    def test_selecting_a_group_and_its_songs_counts_them_once(self):
        view, songs = self._view_with_a_group()
        assert view.get_selection().count_selected_rows() == 3
        assert view.get_selected_songs() == songs

    def test_ctrl_delete_trashes_the_selected_songs(self):
        view, songs = self._view_with_a_group()
        key, modifiers = Gtk.accelerator_parse("<Primary>Delete")
        with patch.object(self.mod, "trash_songs") as trash_songs:
            for controller in view.observe_controllers():
                if isinstance(controller, Gtk.EventControllerKey):
                    controller.emit("key-pressed", key, 0, modifiers)
        trash_songs.assert_called_once_with(view, songs, app.library.librarian)
