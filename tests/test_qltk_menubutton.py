# SPDX-License-Identifier: GPL-2.0-or-later

from gi.repository import Gtk

from quodlibet.qltk import find_widgets
from quodlibet.qltk.menubutton import MenuButton


def _arrows(button):
    widgets = find_widgets(button, Gtk.Widget)
    return [w for w in widgets if w.get_css_name() == "arrow" and w.get_visible()]


def test_arrow_is_shown_without_a_widget():
    assert _arrows(MenuButton(arrow=True))


def test_arrow_is_shown_beside_a_widget():
    assert _arrows(MenuButton(Gtk.Label(label="x"), arrow=True))


def test_no_arrow_unless_asked_for():
    assert not _arrows(MenuButton(Gtk.Label(label="x")))
