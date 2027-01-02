# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import os
import shutil
from collections.abc import Generator, Iterable
from pathlib import Path
from unittest.mock import Mock

import pytest
from gi.repository import Gtk

import quodlibet.config
from quodlibet import app
from quodlibet import qltk
from quodlibet.browsers._base import BrowserError
from quodlibet.browsers.playlists import PlaylistsBrowser
from quodlibet.browsers.playlists.main import PreferencesButton
from quodlibet.browsers.playlists.prefs import DEFAULT_PATTERN_TEXT, Preferences
from quodlibet.browsers.playlists.util import (
    _name_for,
    confirm_save_sorted_playlist_dialog_invoke,
    parse_m3u,
    parse_pls,
)
from quodlibet.library.file import FileLibrary
from quodlibet.library.playlist import _DEFAULT_PLAYLIST_DIR, PlaylistLibrary
from quodlibet.formats import AudioFile
from quodlibet.library import SongFileLibrary
from quodlibet.library.librarians import SongLibrarian
from quodlibet.qltk.songlist import SongList
from quodlibet.util.collection import (
    FileBackedPlaylist,
    Playlist,
    XSPFBackedPlaylist,
)
from quodlibet.util.path import mkdir
from quodlibet.fsn import fsn2uri, fsn2bytes
from tests import (
    TestCase,
    get_data_path,
    mkdtemp,
    _TEMP_DIR,
    init_fake_app,
    destroy_fake_app,
    run_gtk_loop,
)
from tests.gtk_helpers import MockSelData
from tests.helper import activate_menu_item
from tests.test_browsers_search import SONGS
from .helper import dummy_path, __, temp_filename


class ConfigSetupMixin:
    def setUp(self):
        quodlibet.config.init()

    def tearDown(self):
        quodlibet.config.quit()


class TParsePlaylistMixin:
    def test_parse_empty(self):
        with temp_filename() as name:
            with open(name) as f:
                pl = self.Parse(f, name, pl_lib=self.pl_lib)
        assert not pl
        pl.delete()

    def test_parse_onesong(self):
        with temp_filename() as name:
            with open(name, "wb") as af:
                target = self.prefix
                target += fsn2bytes(get_data_path("silence-44-s.ogg"), "utf-8")
                af.write(target)
            with open(name, "rb") as f:
                pl = self.Parse(f, name, pl_lib=self.pl_lib)
        self.assertEqual(len(pl), 1)
        self.assertEqual(pl[0]("title"), "Silence")
        pl.delete()

    def test_parse_onesong_uri(self):
        target = get_data_path("silence-44-s.ogg")
        target = fsn2uri(target).encode("ascii")
        target = self.prefix + target
        with temp_filename() as name:
            with open(name, "wb") as f:
                f.write(target)
            with open(name, "rb") as f:
                pl = self.Parse(f, name, pl_lib=self.pl_lib)
        self.assertEqual(len(pl), 1)
        self.assertEqual(pl[0]("title"), "Silence")
        pl.delete()


class TParseM3U(TestCase, ConfigSetupMixin, TParsePlaylistMixin):
    Parse = staticmethod(parse_m3u)
    prefix = b""

    def setUp(self):
        self.pl_lib = PlaylistLibrary(SongFileLibrary())


class TParsePLS(TestCase, ConfigSetupMixin, TParsePlaylistMixin):
    Parse = staticmethod(parse_pls)
    prefix = b"File1="

    def setUp(self):
        self.pl_lib = PlaylistLibrary(SongFileLibrary())


class TPlaylistIntegration(TestCase):
    DUPLICATES = 1
    SONG = AudioFile(
        {"title": "two", "artist": "mu", "~filename": dummy_path("/dev/zero")}
    )
    SONGS = [
        AudioFile(
            {"title": "one", "artist": "piman", "~filename": dummy_path("/dev/null")}
        ),
        SONG,
        AudioFile(
            {"title": "three", "artist": "boris", "~filename": dummy_path("/bin/ls")}
        ),
        AudioFile(
            {
                "title": "four",
                "artist": "random",
                "album": "don't stop",
                "labelid": "65432-1",
                "~filename": dummy_path("/dev/random"),
            }
        ),
        SONG,
    ]

    def setUp(self):
        quodlibet.config.init()
        self.lib = quodlibet.browsers.tracks.library = SongFileLibrary()
        quodlibet.browsers.tracks.library.librarian = SongLibrarian()
        for af in self.SONGS:
            af.sanitize()
        self.lib.add(self.SONGS)
        self._dir = mkdtemp()
        self.pl = FileBackedPlaylist.new(
            self._dir, "Foobar", self.lib, self.lib.playlists
        )
        self.pl.extend(self.SONGS)

    def tearDown(self):
        self.pl.delete()
        self.lib.destroy()
        self.lib.librarian.destroy()
        quodlibet.config.quit()
        shutil.rmtree(self._dir)

    def test_remove_song(self):
        # Check: library should have one song fewer (the duplicate)
        self.assertEqual(len(self.lib), len(self.SONGS) - self.DUPLICATES)
        self.assertEqual(len(self.pl), len(self.SONGS))

        # Remove an unduplicated song
        self.pl.remove_songs([self.SONGS[0]])
        self.assertEqual(len(self.pl), len(self.SONGS) - 1)

    def test_remove_duplicated_song(self):
        self.assertEqual(self.SONGS[1], self.SONGS[4])
        self.pl.remove_songs([self.SONGS[1]])
        self.assertEqual(len(self.pl), len(self.SONGS) - 2)

    def test_remove_multi_duplicated_song(self):
        self.pl.extend([self.SONG, self.SONG])
        self.assertEqual(len(self.pl), 7)
        self.pl.remove_songs([self.SONG], False)
        self.assertEqual(len(self.pl), 7 - 2 - 2)

    def test_remove_duplicated_song_leave_dupes(self):
        self.pl.remove_songs([self.SONGS[1]], True)
        self.assertEqual(len(self.pl), len(self.SONGS) - 1)

    def test_remove_no_lib(self):
        pl = FileBackedPlaylist.new(self._dir, "Foobar")
        pl.extend(self.SONGS)
        assert len(pl)
        pl.remove_songs(self.SONGS, False)
        assert not len(pl)


class TPlaylistsBrowser(TestCase):
    Bar = PlaylistsBrowser

    ANOTHER_SONG = AudioFile(
        {
            "title": "lonely",
            "artist": "new artist",
            "~filename": dummy_path("/dev/urandom"),
        }
    )

    ALL_SONGS = SONGS + [ANOTHER_SONG]

    def setUp(self):
        self.success = False
        # Testing locally is VERY dangerous without this...
        self.assertTrue(
            _TEMP_DIR in _DEFAULT_PLAYLIST_DIR or os.name == "nt",
            msg=f"Failing, don't want to delete {_DEFAULT_PLAYLIST_DIR}",
        )
        try:
            shutil.rmtree(_DEFAULT_PLAYLIST_DIR)
        except OSError:
            pass

        mkdir(_DEFAULT_PLAYLIST_DIR)

        init_fake_app()

        self.lib = quodlibet.browsers.playlists.library = SongFileLibrary()
        self.lib.librarian = SongLibrarian()
        for af in self.ALL_SONGS:
            af.sanitize()
        self.lib.add(self.ALL_SONGS)

        self.big = pl = FileBackedPlaylist.new(
            _DEFAULT_PLAYLIST_DIR, "Big", self.lib, self.lib.playlists
        )
        pl.extend(SONGS)
        pl.write()

        self.small = pl = XSPFBackedPlaylist.new(
            _DEFAULT_PLAYLIST_DIR, "Small", self.lib, self.lib.playlists
        )
        pl.extend([self.ANOTHER_SONG])
        pl.write()

        PlaylistsBrowser.init(self.lib)

        self.bar = PlaylistsBrowser(self.lib, self.MockConfirmerAccepting)
        self.bar.connect("songs-selected", self._expected)
        self.bar._select_playlist(self.bar.playlists()[0])
        self.expected = None

        # Uses the declining confirmer.
        self.bar_decline = PlaylistsBrowser(self.lib, self.MockConfirmerDeclining)
        self.bar_decline.connect("songs-selected", self._expected_decline)
        self.bar_decline._select_playlist(self.bar_decline.playlists()[0])
        # Note that _do() uses self.expected, but _do() is not called by the
        # testcase for declining the prompt. Tests fail with a shared expected.
        self.expected_decline = None

    def tearDown(self):
        self.small.delete()
        self.big.delete()
        self.bar.destroy()
        self.lib.destroy()
        shutil.rmtree(_DEFAULT_PLAYLIST_DIR)
        destroy_fake_app()

    def _expected(self, bar, songs, sort):
        songs.sort()
        if self.expected is not None:
            self.assertEqual(self.expected, songs)
        self.success = True

    def _expected_decline(self, bar, songs, sort):
        songs.sort()
        if self.expected_decline is not None:
            self.assertEqual(self.expected_decline, songs)
        self.success = True

    def _do(self):
        run_gtk_loop()
        assert self.success or self.expected is None

    def test_saverestore(self):
        # Flush previous signals, etc. Hmm.
        self.expected = None
        self._do()
        self.expected = [SONGS[0]]
        self.bar.filter_text("title = {}".format(SONGS[0]["title"]))
        self.bar._select_playlist(self.bar.playlists()[0])
        self.expected = [SONGS[0]]
        self._do()
        self.bar.save()
        self.bar.filter_text("")
        self.expected = sorted(SONGS)
        self._do()
        self.bar.restore()
        self.bar.activate()
        self.expected = [SONGS[0]]
        self._do()

    def test_active_filter_playlists(self):
        self.bar._select_playlist(self.bar.playlists()[1])

        # Second playlist should not have any of `SONGS`
        assert not self.bar.active_filter(SONGS[0])

        # But it should have `ANOTHER_SONG`
        msg = "Couldn't find song from second playlist"
        assert self.bar.active_filter(self.ANOTHER_SONG), msg

        # ... and setting a reasonable filter on that song should match still
        self.bar.filter_text("lonely")
        msg = "Couldn't find song from second playlist with filter of 'lonely'"
        assert self.bar.active_filter(self.ANOTHER_SONG), msg

        # ...unless it doesn't match that song
        self.bar.filter_text("piman")
        msg = "Shouldn't have matched 'piman' on second list"
        assert not self.bar.active_filter(self.ANOTHER_SONG), msg

    def test_rename(self):
        self.assertEqual(self.bar.playlists()[1], self.small)
        assert self.bar._rename(0, "zBig")
        self.assertEqual(self.bar.playlists()[0], self.small)
        self.assertEqual(self.bar.playlists()[1].name, "zBig")

    def test_rename_empty(self):
        assert not self.bar._rename(0, "", show_error=False)

    def test_default_display_pattern(self):
        pattern_text = self.bar.display_pattern_text
        self.assertEqual(pattern_text, DEFAULT_PATTERN_TEXT)
        assert "<~name>" in pattern_text

    def test_drop_while_filtered_without_selection_creates_playlist(self):
        self.bar._view.get_selection().unselect_all()
        self.bar.filter_text("artist = piman")

        self.bar.reordered([SONGS[0]])
        run_gtk_loop()

        assert len(self.bar.pl_lib) == 3
        assert list(self.bar._get_playlist_songs()) == [SONGS[0]]

    def test_reorder_while_filtered_preserves_hidden_songs(self):
        self.bar._select_playlist(self.big)
        self.bar.filter_text("|(artist = piman, artist = boris)")
        run_gtk_loop()

        visible = [s for s in SONGS if s("artist") in ("piman", "boris")]
        assert len(visible) == 2
        self.bar.reordered(list(reversed(visible)))
        run_gtk_loop()

        assert len(self.big) == len(SONGS)
        for song in SONGS:
            assert song in self.big
        assert [s for s in self.big if s in visible] == list(reversed(visible))

    def test_drop_into_filtered_playlist_preserves_hidden_songs(self):
        self.bar._select_playlist(self.big)
        self.bar.filter_text("artist = piman")
        run_gtk_loop()

        visible = [s for s in SONGS if s("artist") == "piman"]
        assert len(visible) == 1
        self.bar.reordered(visible + [self.ANOTHER_SONG])
        run_gtk_loop()

        assert len(self.big) == len(SONGS) + 1
        for song in SONGS:
            assert song in self.big
        assert self.ANOTHER_SONG in self.big

    def test_songs_deletion_with_background_filter_preserves_hidden_songs(self):
        b = self.bar
        self._fake_browser_pack(b)
        b._select_playlist(self.big)
        quodlibet.config.set("browsers", "background", "artist = piman")
        self.addCleanup(quodlibet.config.set, "browsers", "background", "")
        visible = [s for s in self.big if s("artist") == "piman"]
        assert len(visible) == 1
        app.window.songlist.set_songs(visible)
        app.window.songlist.select_by_func(lambda x: True, scroll=False, one=True)
        original_length = len(self.big)

        ret = b.key_pressed(*self.a_delete_keypress())
        assert ret
        assert len(self.big) == original_length - 1
        for song in SONGS:
            if song not in visible:
                assert song in self.big

    def test_reorder_before_cleared_search_is_applied_preserves_hidden_songs(self):
        self.bar._select_playlist(self.big)
        one, two, three, four, five = SONGS
        self.bar.reordered([three, one])
        assert list(self.big) == [three, two, one, four, five]

    def test_reorder_preserves_songs_on_unmounted_drives(self):
        unmounted = dummy_path("/unmounted/song.ogg")
        self.bar._select_playlist(self.big)
        self.big.append(unmounted)
        self.bar.reordered(SONGS[::-1])
        assert list(self.big) == [*SONGS[::-1], unmounted]

    def _delete_from_big(self, shown, index):
        """Deletes the song at `index` of a song list showing only `shown`"""
        self._fake_browser_pack(self.bar)
        self.bar._select_playlist(self.big)
        run_gtk_loop()
        app.window.songlist.set_songs(shown)
        app.window.songlist.get_selection().select_path((index,))
        assert self.bar.key_pressed(*self.a_delete_keypress())

    def test_delete_preserves_songs_on_unmounted_drives(self):
        unmounted = dummy_path("/unmounted/song.ogg")
        self.big.append(unmounted)
        self._delete_from_big(SONGS, 0)
        assert list(self.big) == [*SONGS[1:], unmounted]

    def test_delete_from_sorted_song_list_keeps_playlist_order(self):
        self._delete_from_big(SONGS[::-1], 0)
        assert list(self.big) == SONGS[:-1]

    def test_delete_while_filtered_removes_the_selected_duplicate(self):
        one = SONGS[0]
        self.big.append(one)
        self.bar._set_text("artist = piman")
        self._delete_from_big([one, one], 1)
        assert list(self.big) == SONGS

    def test_playlist_drag_data_extend_accept(self):
        b = self.bar
        song1 = AudioFile()
        song2 = AudioFile()
        song3 = AudioFile()
        song1["~filename"] = "foo1"
        song2["~filename"] = "foo2"
        song3["~filename"] = "foo3"
        sel = MockSelData()
        qltk.selection_set_songs(sel, [song1, song2, song3])
        filenames = qltk.selection_get_filenames(sel)

        first_pl = b.playlists()[0]
        original_length = len(first_pl)
        # This is usually called by __drag_data_received, but that is heavily
        # dependent on gtk-views, so is more conveniently called manually.
        b._add_drag_data_tracks_to_playlist(first_pl, filenames)
        self.assertEqual(len(first_pl), original_length + 3)

    def test_playlist_drag_data_extend_decline(self):
        b = self.bar_decline
        song1 = AudioFile()
        song2 = AudioFile()
        song3 = AudioFile()
        song1["~filename"] = "foo1"
        song2["~filename"] = "foo2"
        song3["~filename"] = "foo3"
        sel = MockSelData()
        qltk.selection_set_songs(sel, [song1, song2, song3])
        filenames = qltk.selection_get_filenames(sel)

        first_pl = b.playlists()[0]
        original_length = len(first_pl)
        b._add_drag_data_tracks_to_playlist(first_pl, filenames)
        self.assertEqual(len(first_pl), original_length)

    def test_songs_deletion(self):
        b = self.bar
        self._fake_browser_pack(b)
        keyval, state = self.a_delete_keypress()
        # This is selected in setUp() call
        first_pl = b.playlists()[0]
        app.window.songlist.set_songs(first_pl)
        app.window.songlist.select_by_func(lambda x: True, scroll=False, one=True)
        original_length = len(first_pl)
        ret = b.key_pressed(keyval, state)
        assert ret, "Didn't simulate a delete keypress"
        self.assertEqual(len(first_pl), original_length - 1)

    def _in_window(self, browser):
        """Packs `browser` in a window with its own song list,
        showing the selected playlist"""
        window = Gtk.Window()
        window.songlist = SongList(self.lib)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(browser)
        box.append(window.songlist)
        window.set_child(box)
        window.songlist.set_songs(browser._filtered_playlist_songs(), sorted=True)
        self.addCleanup(window.destroy)
        return window.songlist

    def test_change_syncs_other_windows(self):
        """See #4072"""
        other = PlaylistsBrowser(self.lib, self.MockConfirmerAccepting)
        self.addCleanup(other.destroy)
        other._select_playlist(self.big)
        self.bar._select_playlist(self.big)
        songlists = [self._in_window(self.bar), self._in_window(other)]

        # e.g. from the songs context menu
        self.big.extend([self.ANOTHER_SONG])
        for songlist in songlists:
            assert songlist.get_songs() == self.big.songs

        self.big[:] = list(reversed(self.big.songs))
        for songlist in songlists:
            assert songlist.get_songs() == self.big.songs

    def test_sync_keeps_selection(self):
        self.bar._select_playlist(self.big)
        songlist = self._in_window(self.bar)
        selected = self.big.songs[1]
        songlist.select_by_func(lambda row: row[0] is selected, scroll=False)

        self.big.extend([self.ANOTHER_SONG])
        assert songlist.get_selected_songs() == [selected]

    def test_sync_keeps_songs_that_stop_matching_the_search(self):
        song = AudioFile({"~filename": dummy_path("/rated"), "~#rating": 0.8})
        self.lib.add([song])
        self.small[:] = [song]
        self.bar._select_playlist(self.small)
        self.bar._set_text("#(rating > 0.5)")
        songlist = self._in_window(self.bar)

        song["~#rating"] = 0.2
        self.lib.changed([song])
        assert songlist.get_songs() == [song]

    def test_no_sync_if_up_to_date(self):
        """Song (metadata) changes shouldn't reset the song list (see #4179)"""
        self.bar._select_playlist(self.big)
        songlist = self._in_window(self.bar)
        calls = []
        songlist.set_songs = lambda *args, **kwargs: calls.append(args)

        self.lib.changed([self.big.songs[0]])
        assert not calls, "Song list was reset with no change to its songs"

    def test_sort_descending(self):
        browsers = [self.bar, self.bar_decline]
        for b in browsers:
            assert [pl.name for pl in b.playlists()] == ["Big", "Small"]
        quodlibet.config.set("browsers", "playlists_sort_descending", "true")
        try:
            PlaylistsBrowser.resort_all()
            for b in browsers:
                assert [pl.name for pl in b.playlists()] == ["Small", "Big"]
        finally:
            quodlibet.config.set("browsers", "playlists_sort_descending", "false")

    def test_preferences_window_opens(self):
        button = PreferencesButton(self.bar)
        [menu] = qltk.find_widgets(button, Gtk.PopoverMenu)
        assert activate_menu_item(menu, "_Preferences")
        [window] = [w for w in Preferences.windows if isinstance(w, Preferences)]
        assert window.is_visible()
        window.destroy()

    def test_right_click_menu_can_delete_the_playlist(self):
        b = self.bar
        menus = []
        b._view.popup_menu = lambda menu, *_args: menus.append(menu) or True
        b._view.emit("popup-menu")
        before = b.playlists()
        assert activate_menu_item(menus[0], "_Delete")
        assert b.playlists() == before[1:]

    def test_playlist_deletion_ACCEPT(self):
        b = self.bar
        orig_length = len(b.playlists())
        keyval, state = self.a_delete_keypress()
        first_pl = b.playlists()[0]
        second_pl = b.playlists()[1]
        b._select_playlist(first_pl)

        ret = b._PlaylistsBrowser__key_pressed(None, keyval, 0, state)
        assert ret, "Didn't simulate a delete keypress"
        self.assertEqual(len(b.playlists()), orig_length - 1)
        self.assertEqual(b.playlists()[0], second_pl)

    def test_playlist_deletion_CANCEL(self):
        b = self.bar_decline
        orig_length = len(b.playlists())
        keyval, state = self.a_delete_keypress()
        first_pl = b.playlists()[0]
        second_pl = b.playlists()[1]
        b._select_playlist(first_pl)

        ret = b._PlaylistsBrowser__key_pressed(None, keyval, 0, state)
        assert ret, "Didn't simulate a delete keypress"
        self.assertEqual(len(b.playlists()), orig_length)
        self.assertEqual(b.playlists()[0], first_pl)
        self.assertEqual(b.playlists()[1], second_pl)

    def test_import(self):
        def fns(songs):
            return [song("~filename") for song in songs]

        pl_lib = self.bar.pl_lib
        assert len(self.bar.playlists()) == 2, "Should start with two playlists"
        assert len(pl_lib) == 2, f"Started with {pl_lib.keys()}"

        pl_name = "_€3 œufs à Noël"
        pl_path = Path(_TEMP_DIR) / (pl_name + ".m3u")
        with open(pl_path, "wb") as f:
            for fn in fns(SONGS):
                f.write(fsn2bytes(fn, "utf-8") + b"\n")
        pls_added, songs_added = self.bar._import_playlists([str(pl_path)])
        assert pls_added == 1, f"Failed to add {pl_path}"
        assert len(self.bar.songs_lib) == len(self.ALL_SONGS)
        assert songs_added == 0, "Why did we add existing songs?"
        assert len(pl_lib) == 3, f"Got PLs: \n{', '.join(str(pl) for pl in pl_lib)}"
        pls = self.bar.playlists()
        assert len(pls) == 3, f"Got PL rows: {', '.join(str(pl) for pl in pls)}"
        # Leading underscore makes it always the last entry
        imported = pls[-1]
        self.assertEqual(fns(imported.songs), fns(SONGS))

    def test_no_pl_lib(self):
        """Probably not possible in real runtime situations"""
        with pytest.raises(BrowserError):
            assert PlaylistsBrowser(FileLibrary("no-playlists"))

    @staticmethod
    def a_delete_keypress():
        """Return (keyval, state) for a Delete keypress."""
        keyval, accel_mod = Gtk.accelerator_parse("Delete")
        state = Gtk.accelerator_get_default_mod_mask() & accel_mod
        return keyval, state

    @staticmethod
    def _fake_browser_pack(b):
        b.set_vexpand(True)
        app.window.get_child().prepend(b)

    class MockConfirmerAccepting:
        RESPONSE_INVOKE = Gtk.ResponseType.YES

        def __init__(self, *args):
            pass

        def run(self, *args):
            return self.RESPONSE_INVOKE

    class MockConfirmerDeclining:
        RESPONSE_INVOKE = Gtk.ResponseType.YES

        def __init__(self, *args):
            pass

        def run(self, *args):
            return Gtk.ResponseType.CANCEL


class TPlaylistUtils(TestCase):
    def test_naming(self):
        self.assertEqual(_name_for("/foo/bar.m3u"), "bar")
        self.assertEqual(_name_for("/foo/Will.I.Am.m3u"), "Will.I.Am")

    def test_naming_default(self):
        self.assertEqual(_name_for(""), __("New Playlist"))


OWN_ORDER = ["C", "A", "B"]
SORTED_ORDER = ["A", "B", "C"]
DRAGGED_ORDER = ["B", "C", "A"]


@pytest.fixture
def playlist(tmp_path) -> Generator[Playlist, None, None]:
    """A playlist of three songs, in `OWN_ORDER`"""
    init_fake_app()
    library = SongFileLibrary()
    library.librarian = SongLibrarian()
    library.playlists = PlaylistLibrary(library, str(tmp_path))
    songs = [
        AudioFile({"title": title, "~filename": dummy_path(f"/{title}.mp3")})
        for title in OWN_ORDER
    ]
    for song in songs:
        song.sanitize()
    library.add(songs)
    PlaylistsBrowser.init(library)
    yield library.playlists.create_from_songs(songs, title="Rock & Roll")
    library.destroy()
    destroy_fake_app()


def show_sorted(playlist: Playlist, confirmer) -> tuple[PlaylistsBrowser, SongList]:
    """Shows a playlist in a window like the main one, then sorts it by title"""
    browser = PlaylistsBrowser(playlist.songs_lib, confirmer)
    window = Gtk.Window()
    window.songlist = songlist = SongList(playlist.songs_lib)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    box.append(browser)
    box.append(songlist)
    window.set_child(box)
    browser.connect("songs-selected", lambda _b, songs, _s: songlist.set_songs(songs))
    browser._select_playlist(playlist)
    run_gtk_loop()

    songlist.set_column_headers(["title"])
    songlist.toggle_column_sort(songlist.get_columns()[0])
    return browser, songlist


def drag_first_song_to_end(browser: PlaylistsBrowser, songlist: SongList) -> None:
    """Moves the song as dragging does, and tells the browser"""
    model = songlist.get_model()
    model.move_after(model[0].iter, model[-1].iter)
    browser.reordered(songlist.get_songs())
    run_gtk_loop()


def titles(songs: Iterable[AudioFile]) -> list[str]:
    """Song titles, for readable failures"""
    return [song("title") for song in songs]


def test_confirming_drag_in_sorted_list_saves_new_order(playlist):
    accept = TPlaylistsBrowser.MockConfirmerAccepting
    browser, songlist = show_sorted(playlist, accept)
    assert titles(songlist.get_songs()) == SORTED_ORDER

    drag_first_song_to_end(browser, songlist)
    assert titles(playlist) == DRAGGED_ORDER


def test_declining_drag_in_sorted_list_restores_own_order(playlist):
    decline = TPlaylistsBrowser.MockConfirmerDeclining
    browser, songlist = show_sorted(playlist, decline)

    drag_first_song_to_end(browser, songlist)
    assert titles(playlist) == OWN_ORDER
    assert titles(songlist.get_songs()) == OWN_ORDER
    assert not songlist.is_sorted()


def test_declining_drag_keeps_playing_song_that_no_longer_matches_search(playlist):
    decline = TPlaylistsBrowser.MockConfirmerDeclining
    browser, songlist = show_sorted(playlist, decline)
    playing = playlist[1]
    songlist.get_model().go_to(playing)
    browser._set_text("matches nothing")

    drag_first_song_to_end(browser, songlist)
    assert songlist.get_model().current is playing, "Playback lost its place"


def test_sorted_drag_prompt_shows_unescaped_name(playlist):
    confirmer = Mock()
    confirm_save_sorted_playlist_dialog_invoke(None, playlist, confirmer)
    _parent, title, *_rest = confirmer.call_args.args
    assert "'Rock & Roll'" in title
