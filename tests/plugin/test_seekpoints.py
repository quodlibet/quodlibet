# SPDX-License-Identifier: GPL-2.0-or-later

from quodlibet import app
from tests import destroy_fake_app, init_fake_app
from tests.plugin import PluginTestCase


class TSeekPoints(PluginTestCase):
    def setUp(self):
        init_fake_app()

    def tearDown(self):
        destroy_fake_app()

    def test_disabling_stops_the_tracker(self):
        plugin = self.plugins["Seekpoints"].cls()
        plugin.enabled()
        plugin.disabled()
        app.player.paused = False
        assert plugin._tracker._TimeTracker__id is None
