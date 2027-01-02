# SPDX-License-Identifier: GPL-2.0-or-later

"""Plugin windows that have no other tests: each should open over its parent"""

from unittest.mock import patch

import pytest
from gi.repository import Gtk

from quodlibet.ext.playlist.export_to_folder import ExportToFolderDialog
from quodlibet.ext.songsmenu.editplaycount import EditPlaycount
from quodlibet.ext.songsmenu.replaygain import RGDialog, UpdateMode
from quodlibet.ext.songsmenu.tapbpm import TapBpm
from quodlibet.formats import AudioFile
from quodlibet.util import is_osx


@pytest.fixture
def parent():
    window = Gtk.Window()
    yield window
    window.destroy()


def test_replaygain(parent):
    dialog = RGDialog([], parent, UpdateMode.ALWAYS)
    assert dialog.get_transient_for() is parent
    dialog.destroy()


@pytest.mark.skipif(is_osx(), reason="file choosers crash on macOS")
def test_export_to_folder(parent):
    dialog = ExportToFolderDialog(parent, "<title>")
    assert dialog.get_transient_for() is parent
    dialog.destroy()


def test_tap_bpm(parent):
    song = AudioFile({"~filename": "/a"})
    plugin = TapBpm([song])
    plugin.plugin_window = parent
    plugin.plugin_song(song)
    assert plugin._window.get_transient_for() is parent
    plugin._window.destroy()


def test_edit_playcount_saves_the_counts(parent):
    song = AudioFile({"~filename": "/a", "~#playcount": 3, "~#lastplayed": 1})
    plugin = EditPlaycount([song])
    plugin.plugin_window = parent
    with patch.object(Gtk.Dialog, "run", return_value=Gtk.ResponseType.APPLY):
        plugin.plugin_songs([song])
    assert song("~#playcount") == 3
