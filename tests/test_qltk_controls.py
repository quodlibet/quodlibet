# Copyright 2012 Christoph Reiter
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import pytest
from gi.repository import GLib

from tests import TestCase

from quodlibet.qltk.controls import PlayControls, Volume, VolumeMenu
from quodlibet.library import SongLibrary
from quodlibet.player.nullbe import NullPlayer
from quodlibet import config


class TControls(TestCase):
    def setUp(self):
        config.init()
        self.p = NullPlayer()
        self.l = SongLibrary()

    def tearDown(self):
        config.quit()

    def test_controls(self):
        PlayControls(self.p, self.l)

    def test_volume(self):
        Volume(self.p)


@pytest.fixture
def player():
    config.init()
    yield NullPlayer()
    config.quit()


def test_saved_replaygain_mode_is_applied(player):
    config.settext("player", "replaygain_mode", "album")
    Volume(player)
    assert player.replaygain_profiles[0] == ["album", "track"]


def test_invalid_replaygain_mode_falls_back_to_automatic(player):
    config.settext("player", "replaygain_mode", "nope")
    Volume(player)
    assert player.replaygain_profiles[0] is None


def test_choosing_a_replaygain_mode_applies_and_saves_it(player):
    menu = VolumeMenu(player)
    menu.actions.activate_action("replaygain-mode", GLib.Variant("s", "track"))
    assert player.replaygain_profiles[0] == ["track"]
    assert config.gettext("player", "replaygain_mode") == "track"


def test_mute_menu_item_mutes_the_player(player):
    menu = VolumeMenu(player)
    menu.actions.activate_action("mute")
    assert player.mute
