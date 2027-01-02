# Copyright 2012,2014 Christoph Reiter
#             2016-22 Nick Boultbee
#                2019 Ruud van Asseldonk
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import time
from functools import cmp_to_key

from gi.repository import GLib, Gtk

from quodlibet.browsers._base import DisplayPatternMixin
from . import TestCase, destroy_fake_app, init_fake_app, run_gtk_loop
from .helper import realized, visible

from quodlibet import app, config

from quodlibet.browsers.albums import AlbumList
from quodlibet.browsers.albums.models import AlbumItem
from quodlibet.browsers.albums.prefs import Preferences, DEFAULT_PATTERN_TEXT
from quodlibet.browsers.albums.main import (
    compare_title,
    compare_people,
    compare_genre,
    compare_rating,
    compare_date,
    compare_original_date,
)
from quodlibet.formats import AudioFile
from quodlibet.library import SongLibrary, SongLibrarian
from quodlibet.util.collection import Album
from quodlibet.util.cover import CoverManager


SONGS = [
    AudioFile(
        {
            "album": "one",
            "artist": "piman",
            "~filename": "/dev/null",
        }
    ),
    AudioFile(
        {
            "album": "two",
            "artist": "mu",
            "~filename": "/dev/zero",
        }
    ),
    AudioFile(
        {
            "album": "three",
            "artist": "boris",
            "~filename": "/bin/ls",
        }
    ),
    AudioFile(
        {
            "album": "three",
            "artist": "boris",
            "~filename": "/bin/ls2",
        }
    ),
]
SONGS.sort()


class TAlbumPrefs(TestCase):
    def setUp(self):
        config.init()

    def tearDown(self):
        config.quit()

    def test_main(self):
        class Browser(Gtk.Box, DisplayPatternMixin):
            _DEFAULT_PATTERN_TEXT = ""

        widget = Preferences(Browser())
        widget.destroy()


class TAlbumSort(TestCase):
    def _get_album(self, dict_):
        song = AudioFile(dict_)
        album = Album(song)
        album.songs.add(song)
        return AlbumItem(album)

    def assertOrder(self, func, list_):
        key = cmp_to_key(func)
        # sort twice for full line coverage of the compare function
        reversed_ = sorted(list_, key=key, reverse=True)
        sorted_ = sorted(list_, key=key)
        self.assertEqual(reversed_[::-1], sorted_)
        self.assertEqual(list_, sorted_)

    def test_sort_title(self):
        a = self._get_album({"album": "a"})
        b = self._get_album({"album": "b"})
        n = self._get_album({"album": ""})

        self.assertOrder(compare_title, [AlbumItem(None), a, b, n])

    def test_sort_artist(self):
        a = self._get_album({"album": "b", "artist": "x"})
        b = self._get_album({"album": "a", "artist": "y"})
        c = self._get_album({"album": "a", "artist": ""})
        n = self._get_album({"album": ""})

        self.assertOrder(compare_people, [AlbumItem(None), a, b, c, n])

    def test_sort_genre(self):
        a = self._get_album({"album": "b", "genre": "x"})
        b = self._get_album({"album": "a", "genre": "y"})
        c = self._get_album({"album": "a", "genre": ""})
        n = self._get_album({"album": ""})

        self.assertOrder(compare_genre, [AlbumItem(None), a, b, c, n])

    def test_sort_date(self):
        a = self._get_album({"album": "b", "date": "1970"})
        b = self._get_album({"album": "a", "date": "2038"})
        c = self._get_album({"album": "a", "date": ""})
        n = self._get_album({"album": ""})

        self.assertOrder(compare_date, [AlbumItem(None), a, b, c, n])

    def test_sort_original_date(self):
        a = self._get_album({"album": "b", "date": "1970"})
        b = self._get_album({"album": "a", "date": "2038", "originaldate": "1967"})
        c = self._get_album({"album": "a", "date": ""})
        d = self._get_album({"album": "b", "originaldate": "1971"})
        n = self._get_album({"album": ""})

        self.assertOrder(compare_original_date, [AlbumItem(None), b, a, d, c, n])

    def test_sort_rating(self):
        a = self._get_album({"album": "b", "~#rating": 0.5})
        b = self._get_album({"album": "a", "~#rating": 0.25})
        c = self._get_album({"album": "x", "~#rating": 0.0})
        n = self._get_album({"album": "", "~#rating": 0.25})

        self.assertOrder(compare_rating, [AlbumItem(None), a, b, c, n])


class TAlbumBrowser(TestCase):
    def setUp(self):
        config.init()
        app.cover_manager = CoverManager()

        library = SongLibrary()
        library.librarian = SongLibrarian()
        AlbumList.init(library)

        for af in SONGS:
            af.sanitize()
        library.add(SONGS)

        self.bar = AlbumList(library)

        self._id = self.bar.connect("songs-selected", self._selected)
        self._id2 = self.bar.connect("songs-activated", self._activated)
        with realized(self.bar):
            self.bar.filter_text("")
            self._wait()
        self.songs = []
        self.activated = False

    def _activated(self, albumlist):
        self.activated = True

    def _selected(self, albumlist, songs, *args):
        self.songs = songs

    def _wait(self):
        run_gtk_loop()

    def test_right_click_opens_a_menu(self):
        menus = []
        self.bar.view.popup_menu = lambda menu, *_args: menus.append(menu) or True
        self.bar.view.emit("popup-menu")
        assert len(menus) == 1

    def test_activated(self):
        with realized(self.bar):
            view = self.bar.view
            view.row_activated(Gtk.TreePath((0,)), view.get_column(0))
            assert self.activated

    def test_can_filter(self):
        with realized(self.bar):
            assert self.bar.can_filter(None)
            assert self.bar.can_filter("album")
            assert self.bar.can_filter("foobar")
            assert not self.bar.can_filter("~#length")
            assert not self.bar.can_filter("title")

    def test_set_text(self):
        with realized(self.bar):
            self.bar.filter_text("artist=piman")
            self._wait()
            self.assertEqual(len(self.songs), 1)
            self.bar.filter_text("")
            self._wait()
            self.assertEqual(set(self.songs), set(SONGS))

    def test_filter_album(self):
        with realized(self.bar):
            self.bar.filter_text("dsagfsag")
            self._wait()
            self.assertEqual(len(self.songs), 0)
            self.bar.filter_text("")
            self._wait()
            self.bar.filter("album", ["one", "three"])
            self._wait()
            self.assertEqual(len(self.songs), 3)

    def test_filter_artist(self):
        with realized(self.bar):
            self.bar.filter("artist", ["piman"])
            self._wait()
            self.assertEqual(len(self.songs), 1)
            self.assertEqual(self.songs[0]("artist"), "piman")

    def test_header(self):
        assert not self.bar.headers

    def test_showing_albums_scans_their_covers(self):
        init_fake_app()
        self.addCleanup(destroy_fake_app)
        config.set("browsers", "album_covers", True)
        AlbumList.toggle_covers()
        model = self.bar.view.get_model()

        def all_scanned():
            return all(row[0].scanned for row in model if row[0].album)

        with visible(self.bar, 400, 400):
            deadline = time.monotonic() + 2
            while not all_scanned() and time.monotonic() < deadline:
                GLib.MainContext.default().iteration(False)
        assert all_scanned()

    def test_list(self):
        albums = self.bar.list_albums()
        self.assertEqual(set(albums), {s.album_key for s in SONGS})
        self.bar.filter_albums([SONGS[0].album_key])
        self._wait()
        self.assertEqual({s.album_key for s in self.songs}, {SONGS[0].album_key})

    def test_active_filter(self):
        with realized(self.bar):
            self.bar.filter("artist", ["piman"])
            self._wait()
            assert self.bar.active_filter(self.songs[0])
            for s in SONGS:
                if s is not self.songs[0]:
                    assert not self.bar.active_filter(s)

    def test_default_display_pattern(self):
        pattern_text = self.bar.display_pattern_text
        self.assertEqual(pattern_text, DEFAULT_PATTERN_TEXT)
        assert "<album>" in pattern_text

    def tearDown(self):
        self.bar.disconnect(self._id)
        self.bar.disconnect(self._id2)
        self.bar.destroy()
        del self.bar
        app.cover_manager = None
        config.quit()
