# Copyright 2013 Christoph Reiter
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
from pathlib import Path

from gi.repository import Gdk, Gio, Gtk

from quodlibet.formats import DUMMY_SONG, AudioFile
from quodlibet.library import SongFileLibrary, SongLibrarian
from quodlibet.qltk.notif import TaskController
from quodlibet.qltk.queue import QUEUE
from tests import TestCase, init_fake_app, run_gtk_loop

from quodlibet.qltk.browser import FilterMenu
from quodlibet.qltk.quodlibetwindow import (
    ACCELS,
    PLAYBACK_ACCELS,
    PlaybackErrorDialog,
    QuodLibetWindow,
    browser_accels,
)
from quodlibet import browsers
from quodlibet import app
from quodlibet import player
from quodlibet import config


def press_shortcut(window, accel):
    """Runs the window's shortcut for `accel`; returns whether it was handled"""

    trigger = Gtk.ShortcutTrigger.parse_string(accel)
    for controller in window.observe_controllers():
        if not isinstance(controller, Gtk.ShortcutController):
            continue
        for shortcut in controller:
            if shortcut.get_trigger().equal(trigger):
                action, args = shortcut.get_action(), shortcut.get_arguments()
                return action.activate(Gtk.ShortcutActionFlags(0), window, args)
    raise AssertionError(f"No shortcut for {accel}")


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

    def test_shortcuts_use_existing_actions(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        actions = {f"win.{name}" for name in window._action_group.list_actions()}
        accels = ACCELS | PLAYBACK_ACCELS | FilterMenu.ACCELS | browser_accels()
        assert {name.split("::")[0] for name in accels} <= actions
        window.destroy()

    def test_browsers_fill_the_window(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        for name in ("AudioFeeds", "FileSystem", "SearchBar"):
            window.select_browser(name, app.library, app.player)
            run_gtk_loop()
            assert window.songpane.compute_expand(Gtk.Orientation.VERTICAL)
            container = window.songpane.get_parent()
            assert container.compute_expand(Gtk.Orientation.HORIZONTAL), name
        window.destroy()

    def test_number_keys_switch_browser(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        window.show()
        target = browsers.browsers[1]
        assert not isinstance(window.browser, target)
        assert press_shortcut(window, "<Primary>2")
        assert isinstance(window.browser, target)
        window.destroy()

    def test_shift_space_toggles_stop_after_unless_typing(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        window.show()
        window.songlist.grab_focus()
        assert press_shortcut(window, "<Shift>space")
        assert window.stop_after.get_state().get_boolean()
        entry = Gtk.Entry()
        window.set_child(entry)
        entry.grab_focus()
        assert not press_shortcut(window, "<Shift>space")
        window.destroy()

    def test_switching_browser_destroys_the_old_one(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        for name in ["Paned", "AlbumList", "AlbumCollection", "CoverGrid"]:
            window.select_browser(name, app.library, app.player)
            old = window.browser
            window.select_browser("SearchBar", app.library, app.player)
            assert old not in type(old).instances(), name
        window.destroy()

    def test_dropping_a_stream_adds_it_to_the_library(self):
        window = QuodLibetWindow(app.library, app.player, headless=True)
        uri = "http://example.com/a.mp3"
        app.player.can_play_uri = lambda _uri: True
        files = Gdk.FileList.new_from_list([Gio.File.new_for_uri(uri)])
        window._QuodLibetWindow__on_drop_files(None, files, 0, 0)
        assert uri in app.library
        window.destroy()
