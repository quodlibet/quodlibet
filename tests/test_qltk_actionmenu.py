# SPDX-License-Identifier: GPL-2.0-or-later

from quodlibet.qltk.actionmenu import ActionMenu


def test_activating_an_item_runs_its_callback():
    called = []
    menu = ActionMenu()
    action = menu.add_item("_Go", lambda: called.append("go"))
    assert menu.activate_action(f"menu.{action.get_name()}")
    assert called == ["go"]


def test_disabled_items_do_nothing():
    called = []
    menu = ActionMenu()
    action = menu.add_item("_Go", lambda: called.append("go"), enabled=False)
    menu.activate_action(f"menu.{action.get_name()}")
    assert not called


def test_submenu_items_stay_out_of_the_main_section():
    menu = ActionMenu()
    submenu = menu.add_submenu("_More")
    menu.add_item("_Deep", lambda: None, submenu=submenu)
    section = menu.get_menu_model().get_item_link(0, "section")
    assert section.get_n_items() == 1
    assert submenu.get_n_items() == 1
