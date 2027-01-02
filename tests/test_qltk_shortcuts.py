# SPDX-License-Identifier: GPL-2.0-or-later

from gi.repository import Gtk

from quodlibet.qltk.shortcuts import show_shortcuts


def test_shows_the_shortcuts_window():
    parent = Gtk.Window()
    show_shortcuts(parent)
    (window,) = (
        w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.ShortcutsWindow)
    )
    assert window.get_transient_for() is parent
    window.destroy()
    parent.destroy()
