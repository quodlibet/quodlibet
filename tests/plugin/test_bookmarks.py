# SPDX-License-Identifier: GPL-2.0-or-later

from quodlibet.formats import AudioFile
from quodlibet.qltk import get_children
from tests.plugin import plugins


def menu_labels(song):
    plugin = plugins["Go to Bookmark"].cls([song])
    return [item.get_label() for item in get_children(plugin.get_submenu())]


def test_menu_lists_songs_with_bookmarks():
    song = AudioFile({"title": "A Song", "~bookmark": "0:10 Solo"})
    assert menu_labels(song) == ["A Song"]


def test_menu_says_so_if_there_are_no_bookmarks():
    assert menu_labels(AudioFile({"title": "A Song"})) == ["No Bookmarks"]
