# Copyright 2016 Christoph Reiter
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from tests.plugin import PluginTestCase

from quodlibet.player.nullbe import NullPlayer
from quodlibet.library import SongLibrary


class TSeekBar(PluginTestCase):
    def setUp(self):
        self.mod = self.modules["SeekBar"]

    def tearDown(self):
        del self.mod

    def test_create(self):
        self.mod.SeekBar(NullPlayer(), SongLibrary())

    def test_destroying_stops_the_tracker(self):
        player = NullPlayer()
        bar = self.mod.SeekBar(player, SongLibrary())
        bar.destroy()
        player.paused = False
        assert bar._tracker._TimeTracker__id is None
