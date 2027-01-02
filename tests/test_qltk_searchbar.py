# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from gi.repository import Gtk

from quodlibet.qltk.searchbar import MultiSearchBarBox, SearchBarBox
from quodlibet.query import Query

from . import TestCase


class TSearchBarBox(TestCase):
    def test_get_query(self):
        sbb = SearchBarBox()
        assert not sbb.get_query(None)
        a_star = ["artist", "date", "custom"]
        sbb.set_text("foobar")
        expected = Query("foobar", star=a_star)
        self.assertEqual(sbb.get_query(a_star), expected)

    def test_get_query_override_star(self):
        sbb = SearchBarBox(star=["initial"])
        text = "foobar"
        sbb.set_text(text)
        self.assertEqual(sbb.get_query(), Query(text, star=["initial"]))
        another_star = ["another", "star"]
        self.assertEqual(
            sbb.get_query(star=another_star), Query(text, star=another_star)
        )

    def test_primary_l_shortcut_registered(self):
        shortcuts = Gtk.ShortcutController()
        SearchBarBox(shortcuts=shortcuts)
        (shortcut,) = list(shortcuts)
        assert shortcut.get_trigger().to_string() == "<Control>l"


def test_entering_a_query_adds_it_to_the_multiple_queries(tmp_path):
    bar = MultiSearchBarBox(show_multi=True, multi_filename=str(tmp_path / "queries"))
    bar.add_query_item("artist=a")
    assert bar.flow_box.get_child_at_index(0).string == "artist=a"
