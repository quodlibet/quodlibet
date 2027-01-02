# SPDX-License-Identifier: GPL-2.0-or-later

from unittest.mock import PropertyMock, patch

from gi.repository import Gtk

from quodlibet import app
from quodlibet.qltk import find_widgets
from tests import destroy_fake_app, init_fake_app
from tests.plugin import PluginTestCase


class TEqualizer(PluginTestCase):
    def setUp(self):
        init_fake_app()

    def tearDown(self):
        destroy_fake_app()

    def test_preferences_show_the_bands(self):
        plugin = self.plugins["Equalizer"].cls()
        bands = PropertyMock(return_value=[100, 1000])
        with patch.object(type(app.player), "eq_bands", bands):
            prefs = plugin.PluginPreferences(None)
        assert len(find_widgets(prefs, Gtk.Scale)) == 2
