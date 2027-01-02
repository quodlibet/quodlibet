# Copyright 2013 Nick Boultbee
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from unittest.mock import patch

from gi.repository import Gdk, GdkPixbuf

from quodlibet.formats import AudioFile
from quodlibet.qltk.cover import ALBUM_ART_PLUGIN_ID
from tests.plugin import PluginTestCase

from quodlibet import library, config
from quodlibet import app

A_SONG = AudioFile(
    {"~filename": "/dev/null", "artist": "Mr Man", "album": "Bars of Foo"}
)

# Keep IDEs happy
DownloadAlbumArt = AlbumArtWindow = CoverArea = None


# TODO: Some real tests.
class TAlbumArt(PluginTestCase):
    @classmethod
    def setUpClass(cls):
        app.library = library.init()
        config.init()

    @classmethod
    def tearDownClass(cls):
        config.quit()

    def setUp(self):
        globals().update(vars(self.modules[ALBUM_ART_PLUGIN_ID]))
        self.songs = [A_SONG]
        self.plugin = DownloadAlbumArt(self.songs, library)

    def testAlbumArtWindow(self):
        AlbumArtWindow(self.songs)
        # GTK4: destroy() removed, widgets cleaned up automatically

    def test_plugin_shows_its_window(self):
        with patch.object(AlbumArtWindow, "start_search"):
            window = self.plugin.plugin_album(self.songs)
        assert window.is_visible()
        window.destroy()

    def testCoverArea(self):
        CoverArea(None, self.songs[0])
        # GTK4: destroy() removed, widgets cleaned up automatically

    def test_cover_is_shown(self):
        area = CoverArea(None, self.songs[0])
        pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 30, 20)
        area._CoverArea__show_pixbuf(pixbuf)
        assert area.image.get_paintable().get_intrinsic_width() == 30

    def test_thumbnails_are_drawn(self):
        window = AlbumArtWindow(self.songs)
        pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 30, 20)
        texture = Gdk.Texture.new_for_pixbuf(pixbuf)
        window.liststore.append([texture, {"name": "a", "source": "b"}])
        column = window.treeview.get_column(0)
        row = window.liststore.get_iter_first()
        column.cell_set_cell_data(window.liststore, row, False, False)
        assert column.get_cells()[0].get_property("texture") == texture
