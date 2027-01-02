# SPDX-License-Identifier: GPL-2.0-or-later

from gi.repository import Gtk

from quodlibet.ext._shared.squeezebox.util import GetPlayerDialog


def test_player_dialog_offers_the_players():
    parent = Gtk.Window()
    dialog = GetPlayerDialog(parent, [{"name": "Kitchen"}, {"name": "Hall"}], 1)
    assert dialog.get_transient_for() is parent
    assert dialog._val.get_active_text() == "Hall"
    dialog.destroy()
    parent.destroy()
