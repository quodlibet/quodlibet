# Copyright 2013 Christoph Reiter
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
from quodlibet.library import SongFileLibrary, SongLibrarian
from quodlibet.formats import AudioFile
from quodlibet.qltk.notif import TaskController
from tests import TestCase, init_fake_app, run_gtk_loop

from quodlibet.qltk.quodlibetwindow import QuodLibetWindow, PlaybackErrorDialog
from quodlibet import player
from quodlibet import config
from quodlibet import app


class TQuodLibetWindow(TestCase):
    def setUp(self):
        init_fake_app()
        # Ugh
        TaskController.default_instance = TaskController()
        config.init()

    def tearDown(self):
        # Avoid leaking to other tests
        if SongFileLibrary.librarian:
            SongFileLibrary.librarian.destroy()
            SongFileLibrary.librarian = None
        QuodLibetWindow.windows.clear()
        config.quit()

    def test_window(self):
        lib = SongFileLibrary()
        lib.librarian = SongLibrarian()
        pl = player.init_player("nullbe", lib.librarian)
        window = QuodLibetWindow(lib, pl, headless=True)
        assert window in window.windows
        window.destroy()

    def test_playback_error_dialog(self):
        error = player.PlayerError("\xf6\xe4\xfc", "\xf6\xe4\xfc")
        PlaybackErrorDialog(None, error)

    def test_jump_to_playing_song_selects_panes_when_song_is_visible(self):
        song = AudioFile(
            {"~filename": "/first.mp3", "title": "First", "artist": "A", "album": "One"}
        )
        other = AudioFile(
            {
                "~filename": "/second.mp3",
                "title": "Second",
                "artist": "B",
                "album": "Two",
            }
        )
        config.set("browsers", "panes", "artist\talbum")
        window = QuodLibetWindow(app.library, app.player, headless=True)
        try:
            window.select_browser("Paned", app.library, app.player)
            run_gtk_loop()
            app.library.add([song, other])
            window.browser.activate()
            run_gtk_loop()
            app.player.go_to(song)
            run_gtk_loop()
            assert song in window.songlist.get_songs()
            assert [pane.get_selected() for pane in window.browser._panes] == [
                {None},
                {None},
            ]

            window.ui.get_action("/Menu/Song/Jump").activate()
            run_gtk_loop()

            assert window.songlist.get_selected_songs() == [song]
            assert [pane.get_selected() for pane in window.browser._panes] == [
                {"A"},
                {"One"},
            ]
        finally:
            window.destroy()
