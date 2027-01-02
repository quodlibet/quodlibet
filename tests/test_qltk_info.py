# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import os
import tempfile

import pytest
from gi.repository import Gtk

from quodlibet import app
from quodlibet.formats import AudioFile
from tests import TestCase, destroy_fake_app, init_fake_app
from tests.helper import visible

from quodlibet.player.nullbe import NullPlayer
from quodlibet.qltk.info import SongInfo
from quodlibet.library import SongLibrary


SOME_PATTERN = "foo\n[big]<title>[/big] - <artist>"


class FakePatternEdit:
    @property
    def text(self):
        return SOME_PATTERN


class TSongInfo(TestCase):
    def setUp(self):
        init_fake_app()
        fd, self.filename = tempfile.mkstemp()
        os.close(fd)
        self.info = SongInfo(SongLibrary(), NullPlayer(), self.filename)

    def test_save(self):
        fake_edit = FakePatternEdit()
        self.info._on_set_pattern(None, fake_edit, app.player)
        with open(self.filename) as f:
            contents = f.read()
            self.assertEqual(contents, SOME_PATTERN + "\n")

    def tearDown(self):
        destroy_fake_app()
        os.unlink(self.filename)


@pytest.fixture
def info(tmp_path):
    init_fake_app()
    player = NullPlayer()
    info = SongInfo(app.library, player, str(tmp_path / "pattern"))
    player.song = player.info = AudioFile({"~filename": "/a.mp3", "title": "A song"})
    info._update_info(player)
    with visible(info):
        yield info
    destroy_fake_app()


def right_click(label):
    for controller in label.observe_controllers():
        if controller.get_propagation_phase() == Gtk.PropagationPhase.CAPTURE:
            controller.emit("pressed", 1, 2.0, 2.0)


def test_right_clicking_the_text_shows_the_song_menu(info):
    info._label.select_region(0, 0)
    right_click(info._label)
    assert info._menu.get_pointing_to()[0]


def test_right_clicking_selected_text_keeps_the_text_menu(info):
    info._label.select_region(0, 3)
    right_click(info._label)
    assert not info._menu.get_pointing_to()[0]
    extra = info._label.get_extra_menu()
    assert extra.get_item_link(0, "submenu") == info._menu.get_menu_model()
