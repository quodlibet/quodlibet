# Copyright 2013 Christoph Reiter
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
from pathlib import Path

from gi.repository import Gtk

from quodlibet.formats import DUMMY_SONG, AudioFile
from quodlibet.library import SongFileLibrary, SongLibrarian
from quodlibet.qltk.notif import TaskController
from quodlibet.qltk.queue import QUEUE
from tests import TestCase, init_fake_app, run_gtk_loop

from quodlibet.qltk.quodlibetwindow import QuodLibetWindow, PlaybackErrorDialog
from quodlibet import app
from quodlibet import player
from quodlibet import config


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

    def test_closing_the_window_saves_the_queue(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        window.qexpander.model.append([DUMMY_SONG])
        window.destroy()
        run_gtk_loop()
        assert Path(QUEUE).read_text().split() == [DUMMY_SONG("~filename")]

    def test_closing_the_window_stops_queue_autosave(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        window.destroy()
        assert window.qexpander.queue._tid is None

    def test_sidebar_can_be_added_again_after_removal(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        for _ in range(2):
            content = Gtk.Box()
            sidebar = window.add_sidebar(content, "Test")
            assert window.side_book.get_visible()
            assert content.is_ancestor(window)
            window.remove_sidebar(sidebar)
            assert not window.side_book.is_ancestor(window)
        window.destroy()

    def test_sidebar_only_has_tabs_for_several_panels(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        first = window.add_sidebar(Gtk.Box(), "First")
        assert not window.side_book.get_show_tabs()
        second = window.add_sidebar(Gtk.Box(), "Second")
        assert window.side_book.get_show_tabs()
        window.remove_sidebar(first)
        assert not window.side_book.get_show_tabs()
        window.remove_sidebar(second)
        window.destroy()

    def test_playback_error_dialog(self):
        error = player.PlayerError("\xf6\xe4\xfc", "\xf6\xe4\xfc")
        PlaybackErrorDialog(None, error)

    def test_browse_to_playing_song_selects_it_in_every_pane(self):
        song = AudioFile({"~filename": "/1.mp3", "artist": "A", "album": "One"})
        other = AudioFile({"~filename": "/2.mp3", "artist": "B", "album": "Two"})
        config.set("browsers", "panes", "artist\talbum")
        window = QuodLibetWindow(app.library, app.player, headless=True)
        window.select_browser("Paned", app.library, app.player)
        run_gtk_loop()
        app.library.add([song, other])
        window.browser.activate()
        run_gtk_loop()
        app.player.go_to(song)
        run_gtk_loop()

        window.activate_action("win.BrowseToPlaying")
        run_gtk_loop()

        panes = window.browser._panes
        assert [pane.get_selected() for pane in panes] == [{"A"}, {"One"}]
        assert window.songlist.get_selected_songs() == [song]
        window.destroy()
