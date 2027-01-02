# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from tests import TestCase, run_gtk_loop
from tests.helper import visible

from gi.repository import Gtk

from quodlibet import config
from quodlibet.formats import AudioFile
from quodlibet.library import SongLibrary
from quodlibet.qltk import EntryCompletion, find_widgets
from quodlibet.qltk.completion import EntryWordCompletion, LibraryTagCompletion
from quodlibet.qltk.completion import LibraryValueCompletion, set_editor_completion


class TEntryWordCompletion(TestCase):
    def test_ctr(self):
        w = EntryWordCompletion()
        e = Gtk.Entry()
        e.set_completion(w)
        self.assertEqual(w.get_entry(), e)
        self.assertEqual(e.get_completion(), w)


class TLibraryTagCompletion(TestCase):
    def test_ctr(self):
        w = LibraryTagCompletion(SongLibrary())
        e = Gtk.Entry()
        e.set_completion(w)
        self.assertEqual(w.get_entry(), e)
        self.assertEqual(e.get_completion(), w)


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

    def test_suggests_values_without_search_after_typing(self):
        config.set("settings", "eager_search", False)
        library = SongLibrary()
        library.add([AudioFile({"~filename": "/song", "genre": "Jazz"})])
        completion = LibraryValueCompletion("genre", library)
        run_gtk_loop()
        assert [row[0] for row in completion.get_model()] == ["Jazz"]


def test_editor_suggestions_never_take_focus():
    entry = Gtk.Entry()
    set_editor_completion(entry, EntryCompletion(["Brit Pop", "Brit Rock"]))
    [popover] = find_widgets(entry, Gtk.Popover)
    with visible(entry):
        popover.popup()
        [suggestions] = find_widgets(popover, Gtk.TreeView)
        assert not suggestions.grab_focus()


def test_editor_suggestions_get_keys_before_the_editor():
    entry = Gtk.Entry()
    set_editor_completion(entry, EntryCompletion(["Brit Pop"]))
    phases = [
        controller.get_propagation_phase()
        for controller in entry.get_delegate().observe_controllers()
        if isinstance(controller, Gtk.EventControllerKey)
    ]
    assert phases.count(Gtk.PropagationPhase.CAPTURE) == 1
