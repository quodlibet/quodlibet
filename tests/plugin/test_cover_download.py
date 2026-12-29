# Copyright 2018 Nick Boultbee
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from unittest import mock

from gi.repository import GdkPixbuf

from quodlibet.ext.songsmenu.cover_download import DownloadCoverArt, Config
from quodlibet.formats import AudioFile
from quodlibet.plugins import PluginManager
from quodlibet.util.cover.manager import CoverData
from tests import init_fake_app, destroy_fake_app
from tests.plugin import PluginTestCase

from quodlibet import config
from quodlibet import app

A_SONG = AudioFile(
    {"~filename": "/dev/null", "artist": "Mr Man", "album": "Bars of Foo"}
)


class TAlbumArt(PluginTestCase):
    @classmethod
    def setUpClass(cls):
        config.init()
        init_fake_app()

    @classmethod
    def tearDownClass(cls):
        config.quit()
        destroy_fake_app()

    def setUp(self):
        self.mod = self.modules[DownloadCoverArt.PLUGIN_ID]
        self.songs = [A_SONG]
        config.add_section(PluginManager.CONFIG_SECTION)
        config.set(
            PluginManager.CONFIG_SECTION,
            f"{DownloadCoverArt.PLUGIN_ID}_preview_size",
            200,
        )

    def _window(self):
        return self.mod.CoverArtWindow(
            self.songs,
            app.cover_manager,
            transient_for=app.window,
            config=Config(),
            headless=True,
        )

    def test_cover_art_window(self):
        win = self._window()
        win.destroy()

    def test_cannot_save_until_selected_image_has_loaded(self):
        win = self._window()
        cover = CoverData(url="https://example.com/a.png", source="test")
        with mock.patch.object(self.mod, "download") as download:
            win._covers_found(None, "test", [cover])
        message, _cancellable, on_received = download.call_args.args[:3]

        win.flow_box.select_child(win.flow_box.get_child_at_index(0))
        assert not win.button.get_sensitive()

        pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1, 1)
        message.get_response_headers().append("Content-Type", "image/png")
        on_received(message, pixbuf.save_to_bufferv("png", [], [])[1], None)
        assert win.button.get_sensitive()
        win.destroy()
