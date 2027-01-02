# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import os

import pytest

from tests import TestCase, destroy_fake_app, get_data_path, init_fake_app
from .helper import get_temp_copy, visible, wait_until

from gi.repository import Gdk, Gtk

from quodlibet.library import SongLibrary
from quodlibet.qltk.songlist import SongList
from quodlibet.qltk.songlistcolumns import SongListCellAreaBox, create_songlist_column
from quodlibet.qltk.songmodel import PlaylistModel
from quodlibet.formats import AudioFile, MusicFile
import quodlibet.config

import datetime
import time

A_DATETIME = datetime.datetime(year=1999, month=5, day=1, hour=23, minute=11, second=59)


class TSongListColumns(TestCase):
    def setUp(self):
        quodlibet.config.init()
        self.model = object()

    def tearDown(self):
        quodlibet.config.quit()

    def _create_col(self, t):
        return create_songlist_column(self.model, t)

    def _render_column(self, column, **kwargs):
        view = Gtk.TreeView()
        model = PlaylistModel()
        view.set_model(model)
        song = AudioFile({"~filename": os.devnull, "~#rating": 0.6666})
        song.update(kwargs)
        model.append(row=[song])
        view.append_column(column)
        if column.get_resizable():
            column.set_expand(True)

        with visible(view):
            view.columns_autosize()

        text = column.get_cells()[0].get_property("text")
        self.assertIsNot(text, None)
        return text

    def test_date(self):
        column = self._create_col("~#added")
        self._render_column(column)

        # column reuse triggers warning somwhow
        column = self._create_col("~#added")
        self._render_column(column, **{"~#added": 100})

    def test_length(self):
        column = self._create_col("~length")
        self._render_column(column)

    def test_filesize(self):
        column = self._create_col("~#filesize")
        self._render_column(column)

    def test_rating(self):
        column = self._create_col("~rating")
        text = self._render_column(column)
        self.assertNotEqual(text, "0.67")

        column = self._create_col("~#rating")
        text = self._render_column(column)
        self.assertEqual(text, "0.67")

    def test_bitrate(self):
        column = self._create_col("~#bitrate")
        self._render_column(column)

    def test_basename(self):
        column = self._create_col("~basename")
        self._render_column(column)

    def test_pattern(self):
        column = self._create_col("<artist>-<album>")
        self._render_column(column)

    def test_artist(self):
        column = self._create_col("artist")
        self._render_column(column)

    def test_editing_ends_when_cancelled(self):
        column = create_songlist_column(Gtk.ListStore(object), "artist")
        [renderer] = column.get_cells()
        renderer.props.editable = True
        renderer.emit("editing-canceled")
        assert not renderer.props.editable

    def test_people(self):
        column = self._create_col("~people")
        self._render_column(column)

    def test_bpm(self):
        column = self._create_col("bpm")
        text = self._render_column(column, bpm="123")
        self.assertEqual(text, "123")

    def test_initialkey(self):
        column = self._create_col("initialkey")
        text = self._render_column(column, initialkey="F")
        self.assertEqual(text, "F")

    def test_custom_datecol_format(self):
        format = "%Y%m%d %H:%M:%S PLAINTEXT"
        quodlibet.config.settext("settings", "datecolumn_timestamp_format", format)

        stamp = int(time.mktime(A_DATETIME.timetuple()))
        column = self._create_col("~#added")
        text = self._render_column(column, **{"~#added": stamp})
        self.assertEqual(text, "19990501 23:11:59 PLAINTEXT")

    def test_nonconfigured_datecol_format(self):
        # make sure config option is unset by default
        text = quodlibet.config.gettext("settings", "datecolumn_timestamp_format")
        self.assertEqual(text, "")

        # make sure unset config option does not result in the
        # behaviour for testcase for set option above
        stamp = int(time.mktime(A_DATETIME.timetuple()))
        column = self._create_col("~#added")
        text = self._render_column(column, **{"~#added": stamp})
        self.assertNotEqual(text, "19990501 23:11:59 PLAINTEXT")


def test_only_the_playing_row_is_highlighted():
    quodlibet.config.init()
    songs = [AudioFile({"~filename": f"/{i}", "title": "x"}) for i in range(2)]
    songlist = SongList(SongLibrary())
    songlist.model.set(songs)
    colors = []

    class Snapshot(Gtk.Snapshot):
        def append_color(self, color, bounds):
            colors.append((color.alpha, bounds.get_height()))

    area = SongListCellAreaBox()
    rect = Gdk.Rectangle()
    rect.width, rect.height = 50, 20
    songlist.model.go_to(songs[1])
    for row in songlist.model:
        area.apply_attributes(songlist.model, row.iter, False, False)
        area.snapshot(area.create_context(), songlist, Snapshot(), rect, rect, 0, False)
    ((alpha, height),) = colors
    assert 0 < alpha < 0.5
    assert height == 20


@pytest.fixture
def song():
    init_fake_app()
    filename = get_temp_copy(get_data_path("silence-44-s.flac"))
    song = MusicFile(filename)
    song["artist"] = "Foo\nBar, Baz"
    song.write()
    yield song
    os.unlink(filename)
    destroy_fake_app()


def _editable_column(song, tag):
    model = PlaylistModel()
    model.append(row=[song])
    return create_songlist_column(model, tag).get_cells()[0]


@pytest.mark.parametrize("new", ["Quux", "Foo\nQuux", ""])
def test_editing_in_place_saves_to_the_file(song, new):
    _editable_column(song, "artist").emit("edited", "0", new)
    wait_until(
        lambda: MusicFile(song["~filename"]).get("artist", "") == new,
        "the new artist is saved",
    )
    assert song.get("artist", "") == new


def test_editing_in_place_starts_with_separate_values(song):
    entry = Gtk.Entry()
    _editable_column(song, "artist").emit("editing-started", entry, "0")
    assert entry.get_text() == "Foo\nBar, Baz"


def test_confirming_an_unchanged_value_leaves_the_song_alone(song):
    before = dict(song)
    _editable_column(song, "artist").emit("edited", "0", song["artist"])
    assert dict(song) == before


def test_editing_ends_when_confirming_an_unchanged_value(song):
    renderer = _editable_column(song, "artist")
    renderer.props.editable = True
    renderer.emit("edited", "0", song["artist"])
    assert not renderer.props.editable
