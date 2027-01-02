# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import shelve
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from gi.repository import Gtk

from tests.plugin import PluginTestCase


class TLastFMSync(PluginTestCase):
    def setUp(self):
        self.mod = self.modules["Last.fm Sync"]
        self.plugin = self.mod.LastFMSync()

    def test_runner_saves_cache_from_worker_thread(self):
        cache = self.mod.LastFMSyncCache("user")

        with TemporaryDirectory() as dir_:
            self.plugin.CACHE_PATH = str(Path(dir_, "lastfmsync.db"))
            with patch.object(
                self.mod.LastFMSyncCache, "update_charts", return_value=True
            ):
                thread = threading.Thread(target=self.plugin.runner, args=(cache,))
                thread.start()
                thread.join()

            with shelve.open(self.plugin.CACHE_PATH) as shelf:
                assert shelf["user"].username == "user"

    def test_window_opens_over_its_parent(self):
        parent = Gtk.Window()
        window = self.mod.LastFMSyncWindow(parent)
        assert window.get_title() == "Last.fm Sync"
        assert window.get_transient_for() is parent
        window.destroy()
        parent.destroy()
