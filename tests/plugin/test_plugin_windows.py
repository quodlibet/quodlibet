# SPDX-License-Identifier: GPL-2.0-or-later

"""Plugin windows that have no other tests: each should open over its parent"""

from unittest.mock import Mock, patch

import pytest
from gi.repository import Gtk

from quodlibet.ext.playlist.export_to_folder import ExportToFolderDialog
from quodlibet.ext.songsmenu.console import ConsoleWindow, PyConsole
from quodlibet.ext.songsmenu.editplaycount import EditPlaycount
from quodlibet.ext.songsmenu.filterall import FilterAll, SelectionWindow
from quodlibet.ext.songsmenu.replaygain import ReplayGain, RGDialog
from quodlibet.ext.songsmenu.tapbpm import TapBpm
from quodlibet.formats import AudioFile
from quodlibet.util import is_osx
from quodlibet.util.songwrapper import list_wrapper


@pytest.fixture
def parent():
    window = Gtk.Window()
    yield window
    window.destroy()


def close_visible(kind: type[Gtk.Window]) -> None:
    """Checks there is one visible window of that kind, and closes it"""
    [window] = [
        w for w in Gtk.Window.list_toplevels() if isinstance(w, kind) and w.is_visible()
    ]
    window.destroy()


def test_replaygain(parent):
    plugin = ReplayGain([])
    plugin.plugin_window = parent
    plugin.plugin_albums([])
    with patch.object(plugin, "plugin_finish") as save_tags:
        close_visible(RGDialog)
    save_tags.assert_called_once()


def test_python_console():
    song = AudioFile({"~filename": "/a"})
    PyConsole([song]).plugin_songs(list_wrapper([song]))
    close_visible(ConsoleWindow)


def test_filter_on_any_tag(parent):
    song = AudioFile({"~filename": "/a", "artist": "b"})
    parent.browser = Mock()
    plugin = FilterAll([song])
    plugin.plugin_window = parent
    plugin.plugin_songs([song])
    close_visible(SelectionWindow)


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
