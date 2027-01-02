# SPDX-License-Identifier: GPL-2.0-or-later

from gi.repository import Gtk

from quodlibet._main import Application
from tests import run_gtk_loop


def test_quit_destroys_the_main_window():
    app = Application()
    app.window = Gtk.Window()
    app.quit()
    run_gtk_loop()
    assert app.window not in Gtk.Window.list_toplevels()
