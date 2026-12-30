# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from tests import TestCase, run_gtk_loop

from gi.repository import Gtk

from quodlibet import config
from quodlibet.formats import AudioFile
from quodlibet.library import SongLibrary
from quodlibet.qltk.completion import EntryWordCompletion, LibraryTagCompletion
from quodlibet.qltk.completion import LibraryValueCompletion


class TEntryWordCompletion(TestCase):
    def test_ctr(self):
        w = EntryWordCompletion()
        e = Gtk.Entry()
        e.set_completion(w)
        self.assertEqual(w.get_entry(), e)
        self.assertEqual(e.get_completion(), w)
        e.destroy()


class TLibraryTagCompletion(TestCase):
    def test_ctr(self):
        w = LibraryTagCompletion(SongLibrary())
        e = Gtk.Entry()
        e.set_completion(w)
        self.assertEqual(w.get_entry(), e)
        self.assertEqual(e.get_completion(), w)
        e.destroy()


class TLibraryValueCompletion(TestCase):
    def setUp(self):
        config.init()

    def tearDown(self):
        config.quit()

    def test_ctr(self):
        w = LibraryValueCompletion("artist", SongLibrary())
        e = Gtk.Entry()
        e.set_completion(w)
        self.assertEqual(w.get_entry(), e)
        self.assertEqual(e.get_completion(), w)
        e.destroy()

    def test_suggests_values_without_search_after_typing(self):
        config.set("settings", "eager_search", False)
        library = SongLibrary()
        library.add([AudioFile({"~filename": "/song", "genre": "Jazz"})])
        completion = LibraryValueCompletion("genre", library)
        run_gtk_loop()
        assert [row[0] for row in completion.get_model()] == ["Jazz"]
