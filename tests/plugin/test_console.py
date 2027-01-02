# Copyright 2017 Christoph Reiter
#           2021 halfbrained@github
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from gi.repository import Gdk, Gtk

from quodlibet.formats import AudioFile
from quodlibet.qltk import find_widgets
from quodlibet.util.songwrapper import SongWrapper
from tests.plugin import PluginTestCase

AUDIO_FILE = SongWrapper(AudioFile({"~filename": "/tmp/foobar"}))


class Dummy:
    dummy_val = "str!"

    def dummy_meth(self, arg, varg=101):
        pass


DUMMY_COMPLETIONS = [
    ("dummy_meth", " (arg, varg=101)"),
    ("dummy_val", ""),
]
NAMESPACE_COMPLETIONS = ("dummy", "")


class TConsole(PluginTestCase):
    def setUp(self):
        self.mod = self.modules["Python Console Sidebar"]

    def tearDown(self):
        del self.mod

    def test_sidebar_plugin(self):
        plugin = self.mod.PyConsoleSidebar()
        plugin.enabled()
        assert isinstance(plugin.create_sidebar(), Gtk.Widget), True
        plugin.plugin_on_songs_selected([AUDIO_FILE])
        self.assertEqual(plugin.console.namespace.get("songs"), [AUDIO_FILE])
        plugin.disabled()

    def test_console_completion(self):
        plugin = self.mod.PyConsoleSidebar()
        plugin.enabled()

        plugin.console.namespace["dummy"] = Dummy()

        comp = plugin.console.get_completion_items("dummy.")
        self.assertEqual(comp, DUMMY_COMPLETIONS)

        comp = plugin.console.get_completion_items("")
        assert NAMESPACE_COMPLETIONS in comp

        plugin.disabled()

    def test_return_runs_the_command_line(self):
        plugin = self.mod.PyConsoleSidebar()
        plugin.enabled()
        console = plugin.console
        console.set_command_line("answer = 42")
        key = next(
            c
            for c in console.view.observe_controllers()
            if isinstance(c, Gtk.EventControllerKey)
        )
        assert key.emit("key-pressed", Gdk.KEY_Return, 0, 0)
        assert console.namespace["answer"] == 42
        plugin.disabled()

    def test_completion_dialog_lists_the_choices(self):
        parent = Gtk.Window()
        dialog = self.mod.ListChoiceDialog(parent, [("a", "int"), ("b", "str")])
        assert len(find_widgets(dialog, Gtk.ListBoxRow)) == 2
        dialog.destroy()
        parent.destroy()
