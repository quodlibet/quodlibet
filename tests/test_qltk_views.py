# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from unittest.mock import Mock

from tests import TestCase, run_gtk_loop
from quodlibet.qltk.views import (
    HintedTreeView,
    AllTreeView,
    BaseView,
    TreeViewColumn,
    DragScroll,
    MultiDragTreeView,
    RCMTreeView,
    DragIconTreeView,
)
import quodlibet.config
from quodlibet.qltk import get_children
from quodlibet.util import is_windows
from gi.repository import Gtk, Gdk, Graphene, Pango

import pytest

from . import skipIf
from .helper import send_key_click, visible, send_button_click, realized, wait_until


def _fill_view(view):
    """Adds a model with 100 text rows and a column to display them.

    Returns the model.
    """

    model = Gtk.ListStore(str)
    column = Gtk.TreeViewColumn("foo")
    title = Gtk.CellRendererText()
    column.pack_start(title, True)
    column.add_attribute(title, "text", 0)
    view.append_column(column)
    for _x in range(100):
        model.append(row=["foo"])
    view.set_model(model)
    return model


class THintedTreeView(TestCase):
    def setUp(self):
        quodlibet.config.init()
        self.c = AllTreeView()

    def test_exists(self):
        assert self.c

    def tearDown(self):
        self.c.destroy()
        quodlibet.config.quit()


class TBaseView(TestCase):
    def setUp(self):
        self.m = Gtk.ListStore(str)
        self.c = BaseView(model=self.m)

    def test_selection_changed(self):
        events = []

        def on_selection_changed(*args):
            events.append(args)

        self.c.connect("selection-changed", on_selection_changed)

        self.m.append(row=["foo"])
        self.c.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.c.get_selection().select_all()
        assert events

    def test_remove(self):
        self.m.append(row=["foo"])
        self.c.remove_iters([self.m[0].iter])
        assert not len(self.m)

        self.m.append(row=["foo"])
        self.c.remove_iters([])
        assert len(self.m)

        self.c.remove_paths([self.m[0].path])
        assert not len(self.m)

    def test_key_events(self):
        with visible(self.c):
            send_key_click(self.c, "<Primary>Right")
            send_key_click(self.c, "<Primary>Left")

    def test_select_func(self):
        self.m.append(row=["foo"])
        self.m.append(row=["bar"])
        assert self.c.select_by_func(lambda r: True)
        assert not self.c.select_by_func(lambda r: False)
        self.c.select_by_func(lambda r: False, scroll=False, one=True)

    def test_iter_select_func(self):
        # empty
        assert not self.c.iter_select_by_func(lambda r: False)
        assert not self.c.iter_select_by_func(lambda r: True)

        self.m.append(row=["foo"])
        self.m.append(row=["bar"])
        self.m.append(row=["foo"])
        self.c.remove_selection()
        assert self.c.iter_select_by_func(lambda r: r[0] == "foo")
        selection = self.c.get_selection()
        model, iter_ = selection.get_selected()
        self.assertEqual(model.get_path(iter_)[:], [0])
        assert self.c.iter_select_by_func(lambda r: r[0] == "foo")
        model, iter_ = selection.get_selected()
        self.assertEqual(model.get_path(iter_)[:], [2])
        assert self.c.iter_select_by_func(lambda r: r[0] == "foo")
        model, iter_ = selection.get_selected()
        self.assertEqual(model.get_path(iter_)[:], [0])
        assert self.c.iter_select_by_func(lambda r: r[0] == "bar")
        model, iter_ = selection.get_selected()
        self.assertEqual(model.get_path(iter_)[:], [1])
        assert not self.c.iter_select_by_func(lambda r: r[0] == "bar")

    def test_remove_select_single(self):
        # empty
        self.c.remove_selection()

        model = _fill_view(self.c)

        # select first and remove
        selection = self.c.get_selection()
        length = len(model)
        selection.select_path(model[0].path)
        self.c.remove_selection()
        self.assertEqual(len(model), length - 1)
        model, iter_ = selection.get_selected()

        # afterwards the first is selected
        self.assertEqual(model[iter_].path, model[0].path)

    def test_remove_select_multiple(self):
        selection = self.c.get_selection()
        selection.set_mode(Gtk.SelectionMode.MULTIPLE)

        # empty
        self.c.remove_selection()

        model = _fill_view(self.c)

        # select first two and remove
        selection = self.c.get_selection()
        length = len(model)
        selection.select_range(model[0].path, model[1].path)
        self.c.remove_selection()
        self.assertEqual(len(model), length - 2)

        # afterwards the first is selected
        model, paths = selection.get_selected_rows()
        self.assertEqual(paths, [model[0].path])

    def test_without_model(self):
        column = TreeViewColumn()
        self.c.append_column(column)

        column = self.c.get_columns()[0]
        column.set_sort_indicator(True)
        self.c.set_search_column(0)

        with self.c.without_model() as model:
            self.assertEqual(model, self.m)
            assert self.c.get_model() is None

        self.assertEqual(self.c.get_search_column(), 0)
        column = self.c.get_columns()[0]
        assert column.get_sort_indicator()

    def test_set_drag_dest(self):
        x, y = self.c.convert_bin_window_to_widget_coords(0, 0)

        # empty model
        self.c.unset_drag_dest()
        self.c.set_drag_dest(x, y)
        path, pos = self.c.get_drag_dest_row()
        assert path is None

        # filled model but not realized, fall back to last path
        model = _fill_view(self.c)
        self.c.set_drag_dest(x, y)
        path, pos = self.c.get_drag_dest_row()
        self.assertEqual(model[-1].path, path)

        # realized now, so the first path
        with realized(self.c):
            x, y = self.c.convert_bin_window_to_widget_coords(0, 0)

            self.c.unset_drag_dest()
            self.c.set_drag_dest(x, y, into_only=False)
            path, pos = self.c.get_drag_dest_row()
            self.assertEqual(model[0].path, path)
            self.assertEqual(pos, Gtk.TreeViewDropPosition.BEFORE)

            self.c.unset_drag_dest()
            self.c.set_drag_dest(x, y, into_only=True)
            path, pos = self.c.get_drag_dest_row()
            self.assertEqual(model[0].path, path)
            self.assertEqual(pos, Gtk.TreeViewDropPosition.INTO_OR_BEFORE)

    def tearDown(self):
        self.c.destroy()


class TMultiDragTreeView(TestCase):
    def setUp(self):
        self.c = MultiDragTreeView()
        _fill_view(self.c)

    def test_click(self):
        with visible(self.c):
            send_button_click(self.c, Gdk.BUTTON_PRIMARY)
            send_button_click(self.c, Gdk.BUTTON_PRIMARY, primary=True)


class TRCMTreeView(TestCase):
    def setUp(self):
        self.c = RCMTreeView()
        _fill_view(self.c)

    def test_right_click(self):
        with visible(self.c):
            send_button_click(self.c, Gdk.BUTTON_SECONDARY)
            send_button_click(self.c, Gdk.BUTTON_SECONDARY, primary=True)

    def test_popup(self):
        menu = Gtk.PopoverMenu()
        selection = self.c.get_selection()
        selection.set_mode(Gtk.SelectionMode.MULTIPLE)

        with visible(self.c):
            # the popup only shows if the underlying row is selected,
            # so select all first
            selection.select_all()
            assert self.c.popup_menu(menu, Gdk.BUTTON_SECONDARY, 0)

    def test_right_click_targets_the_row_under_the_pointer(self):
        with visible(self.c, 200, 200):
            row = self.c.get_background_area(Gtk.TreePath((3,)), None)
            # a gesture reports widget coords, offset from the bin window
            # by the header, which is about one row high
            point = self.c.convert_bin_window_to_widget_coords(2, row.y + 2)
            self.c._RCMTreeView__check_popup(*point)
            assert self.c.get_cursor()[0] == Gtk.TreePath((3,))

    def test_right_clicks_on_headers_are_left_to_them(self):
        gesture = Mock()
        with visible(self.c, 200, 200):
            self.c._RCMTreeView__button_pressed(gesture, 1, 5, 2)
        gesture.set_state.assert_called_once_with(Gtk.EventSequenceState.DENIED)

    def test_popup_points_at_the_cursor_row(self):
        menu = Gtk.PopoverMenu()
        with visible(self.c, 200, 200):
            self.c.set_cursor(Gtk.TreePath((2,)))
            run_gtk_loop()
            assert self.c.popup_menu(menu, Gdk.BUTTON_SECONDARY, 0)
            assert menu.get_parent() is self.c.get_root()
            # not the view's centre, which is where an unpositioned popover goes
            rect = menu.get_pointing_to()[1]
            assert (rect.width, rect.height) == (1, 1)
            row = self.c.get_background_area(Gtk.TreePath((2,)), None)
            x, y = self.c.convert_bin_window_to_widget_coords(0, row.y + row.height)
            # the menu is placed relative to the window, which may have a title bar
            below = Graphene.Point().init(x, y)
            _, at = self.c.compute_point(self.c.get_root(), below)
            assert (rect.x, rect.y) == (at.x, at.y)


class TDragIconTreeView(TestCase):
    def setUp(self):
        self.c = DragIconTreeView()
        _fill_view(self.c)

    def test_create_drag_icon(self):
        model = self.c.get_model()
        all_paths = [row.path for row in model]

        assert not self.c.create_multi_row_drag_icon(all_paths, 1)
        with visible(self.c):
            assert self.c.create_multi_row_drag_icon(all_paths, 1)
            assert not self.c.create_multi_row_drag_icon([], 1)
            self.assertTrue(self.c.create_multi_row_drag_icon([all_paths[0]], 10))


class TDragScroll(TestCase):
    def setUp(self):
        class ScrollClass(BaseView, DragScroll):
            pass

        self.c = ScrollClass()
        _fill_view(self.c)

    @skipIf(is_windows(), "fixme")
    def test_basic(self):
        self.c.scroll_motion(0, 0)
        self.c.scroll_motion(42, 42)
        self.c.scroll_motion(999, 999)
        self.c.scroll_disable()


class TTreeViewColumn(TestCase):
    def test_main(self):
        TreeViewColumn(title="foo")
        area = Gtk.CellAreaBox()
        tvc = TreeViewColumn(cell_area=area)
        self.assertEqual(tvc.get_area(), area)


def test_only_cut_off_cells_have_their_full_text_as_a_hint():
    view = HintedTreeView(model=Gtk.ListStore(str))
    renderer = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
    column = Gtk.TreeViewColumn("x", renderer, text=0)
    column.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
    column.set_fixed_width(80)
    view.append_column(column)
    view.get_model().append(["a & b " * 20])
    view.get_model().append(["a"])
    with visible(view, 80, 200):
        long, short = (
            view._truncated_cell(row.path, column, 5) for row in view.props.model
        )
    assert long == (renderer, "a &amp; b " * 20)
    assert short is None


def test_drop_marker_is_drawn_and_cleared():
    view = BaseView()
    _fill_view(view)
    with visible(view, 200, 200):
        view.set_drag_dest(10, 10)
        wait_until(lambda: view.get_height() > 0, "the view is laid out")
        view.get_parent().snapshot_child(view, Gtk.Snapshot())
        assert view.get_drag_dest_row()[0] is not None
        view.unset_drag_dest()
        assert view.get_drag_dest_row()[0] is None


def test_inline_editor_covers_its_row():
    view = BaseView(model=Gtk.ListStore(str))
    for name in "abc":
        view.get_model().append([name])
    renderer = Gtk.CellRendererText(editable=True)
    column = Gtk.TreeViewColumn("Name", renderer, text=0)
    view.append_column(column)
    with visible(view, 200, 200):
        view.set_cursor(Gtk.TreePath(1), column, start_editing=True)
        [editor] = [c for c in get_children(view) if isinstance(c, Gtk.CellEditable)]
        wait_until(lambda: editor.get_height() > 0, "the editor is placed")
        row = view.get_cell_area(Gtk.TreePath(1), column)
        _, top = view.convert_bin_window_to_widget_coords(row.x, row.y)
        _, bounds = editor.compute_bounds(view)
        assert bounds.get_center().y == pytest.approx(top + row.height / 2, abs=2)
