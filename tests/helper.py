# Copyright 2013 Christoph Reiter
#           2015 Anton Shestakov
#        2017-22 Nick Boultbee
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import os
import contextlib
import sys
import shutil
import locale
import errno
import io
import time
from collections.abc import Callable
from pathlib import Path

from gi.repository import Gtk, Gdk, Gio, GLib

from quodlibet.util.i18n import GlibTranslations
from quodlibet.fsn import fsnative

from quodlibet.qltk import get_primary_accel_mod
from quodlibet.util.path import normalize_path
from tests import run_gtk_loop


def menu_item_labels(model: Gio.MenuModel) -> list[str]:
    """Flatten a Gio.Menu model to the list of its item labels.

    Recurses into sections but not submenus.
    """
    labels = []
    for i in range(model.get_n_items()):
        section = model.get_item_link(i, Gio.MENU_LINK_SECTION)
        if section is not None:
            labels.extend(menu_item_labels(section))
            continue
        label = model.get_item_attribute_value(i, Gio.MENU_ATTRIBUTE_LABEL, None)
        if label is not None:
            labels.append(label.get_string())
    return labels


def activate_menu_item(menu: Gtk.PopoverMenu, *labels: str) -> bool:
    """Activate the item with the last of `labels`, as if it were clicked.

    Any labels before that are the submenus to go through.
    Returns whether there was an enabled action to activate.
    """

    def find(model, label):
        for i in range(model.get_n_items()):
            section = model.get_item_link(i, Gio.MENU_LINK_SECTION)
            if section is not None:
                found = find(section, label)
                if found:
                    return found
            value = model.get_item_attribute_value(i, Gio.MENU_ATTRIBUTE_LABEL, None)
            if value is not None and value.get_string() == label:
                return model, i
        return None

    model = menu.get_menu_model()
    *submenus, last = labels
    for label in submenus:
        found = find(model, label)
        assert found, f"No submenu {label!r}"
        model = found[0].get_item_link(found[1], Gio.MENU_LINK_SUBMENU)
    found = find(model, last)
    assert found, f"No item {last!r} in {menu_item_labels(model)}"
    model, index = found
    action = model.get_item_attribute_value(index, Gio.MENU_ATTRIBUTE_ACTION, None)
    target = model.get_item_attribute_value(index, Gio.MENU_ATTRIBUTE_TARGET, None)
    return menu.activate_action(action.get_string(), target)


def dummy_path(path):
    path = fsnative(path)
    if os.name == "nt":
        return normalize_path("z:\\" + path.replace("/", "\\"))
    return path


@contextlib.contextmanager
def locale_numeric_conv(decimal_point=".", grouping=None, thousands_sep=","):
    """Temporarily change number formatting conventions.

    By default this uses en_US conventions.
    """
    grouping = grouping or [3, 3, 0]
    # XXX: locale internals
    override = locale._override_localeconv
    old = override.copy()
    try:
        override["decimal_point"] = decimal_point
        override["grouping"] = grouping
        override["thousands_sep"] = thousands_sep
        yield
    finally:
        override.clear()
        override.update(old)


def _send_key_click_event(widget, **kwargs):
    """Returns True if the event was handled.

    GTK4: Synthetic event creation is not supported via the public API.
    This function is a no-op stub; tests using it are smoke tests only.
    """

    assert widget.get_realized()
    assert widget.get_visible()
    run_gtk_loop()
    return 0


def send_key_click(widget, accel, recursive=False):
    """Send a key press and release event to a widget or
    to all widgets in the hierarchy if recursive is True.

    The widget has to be visible for this to work, so this is needed:

    with visible(widget):
        send_key_click(widget, "<ctrl>a")

    Returns how often the event was handled.
    """

    key, mods = Gtk.accelerator_parse(accel)
    assert key is not None
    assert mods is not None

    assert isinstance(widget, Gtk.Widget)
    return _send_key_click_event(widget, state=mods, keyval=key)


def _send_button_click_event(widget, **kwargs):
    """Returns True if the event was handled.

    GTK4: Synthetic event creation is not supported via the public API.
    This function is a no-op stub; tests using it are smoke tests only.
    """

    assert widget.get_realized()
    assert widget.get_visible()
    run_gtk_loop()
    return 0


def send_button_click(widget, button, primary=False, shift=False, recursive=False):
    """See send_key_click_event"""

    state = Gdk.ModifierType(0)
    if primary:
        state |= get_primary_accel_mod()
    if shift:
        state |= Gdk.ModifierType.SHIFT_MASK

    assert isinstance(widget, Gtk.Widget)
    return _send_button_click_event(widget, button=button, state=state)


@contextlib.contextmanager
def realized(widget):
    """Makes sure the widget is realized.

    view = Gtk.TreeView()
    with realized(view):
        do_something(view)
    """

    own_window = False
    # GTK4: get_root() replaces get_toplevel()
    toplevel = widget.get_root()
    if not isinstance(toplevel, Gtk.Window):
        window = Gtk.Window()
        window.set_child(widget)
        own_window = True
    else:
        window = toplevel

    # realize all widgets without showing them
    window.present()
    run_gtk_loop()
    assert widget.get_realized()
    assert window.get_realized()
    yield widget

    if own_window:
        window.set_child(None)
        window.destroy()

    run_gtk_loop()


def run_until_allocated(widget, timeout=5.0):
    """Iterate the main loop until `widget` has been given a size.

    Layout happens on a frame clock tick,
    so a single main loop drain isn't enough to see a real allocation.
    """

    context = GLib.MainContext.default()
    deadline = time.monotonic() + timeout
    while widget.get_width() == 0 and time.monotonic() < deadline:
        context.iteration(False)


@contextlib.contextmanager
def visible(widget, width=None, height=None):
    """Makes sure the widget is visible and allocated.

    view = Gtk.TreeView()
    with visible(view):
        do_something(view)
    """

    own_window = False
    toplevel = widget.get_root()
    if not isinstance(toplevel, Gtk.Window):
        window = Gtk.Window()
        window.set_child(widget)
        own_window = True
    else:
        window = toplevel

    if width is not None and height is not None:
        # Size the widget itself: the window is larger by its decorations.
        widget.set_size_request(width, height)

    window.present()
    run_until_allocated(widget)
    assert widget.get_visible()
    assert window.get_visible()
    yield widget
    run_gtk_loop()
    window.hide()

    if own_window:
        window.set_child(None)
        window.destroy()

    run_gtk_loop()


def wait_until(condition: Callable[[], bool], description: str, timeout: float = 5):
    """Runs the main loop until `condition()` is true, or fails after `timeout` seconds.

    wait_until(lambda: window.is_active(), "the window is active")
    """
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, f"Timed out waiting until {description}"
        time.sleep(0.01)
        run_gtk_loop()


@contextlib.contextmanager
def preserve_environ():
    old = os.environ.copy()
    yield
    # don't touch existing values as os.environ is broken for empty
    # keys on Windows: http://bugs.python.org/issue20658
    for key in list(os.environ.keys()):
        if key not in old:
            del os.environ[key]
    for key, value in old.items():
        if key not in os.environ or os.environ[key] != value:
            os.environ[key] = value


@contextlib.contextmanager
def capture_output():
    """
    with capture_output() as (stdout, stderr):
        some_action()
    print stdout.getvalue(), stderr.getvalue()
    """

    err = io.TextIOWrapper(
        io.BytesIO(), encoding="utf-8", write_through=True, newline="\n"
    )
    err.getvalue = lambda: err.buffer.getvalue().decode()
    out = io.TextIOWrapper(
        io.BytesIO(), encoding="utf-8", write_through=True, newline="\n"
    )
    out.getvalue = lambda: out.buffer.getvalue().decode()
    old_err = sys.stderr
    old_out = sys.stdout
    sys.stderr = err
    sys.stdout = out

    try:
        yield (out, err)
    finally:
        sys.stderr = old_err
        sys.stdout = old_out


@contextlib.contextmanager
def temp_filename(*args, as_path=False, **kwargs):
    """
    Creates an empty file, returning the normalized path to it,
    and removes it when done.

        with temp_filename() as filename:
            with open(filename, 'w') as h:
                h.write("foo")
            do_stuff(filename)
    """

    from tests import mkstemp

    try:
        del kwargs["as_path"]
    except KeyError:
        pass
    fd, filename = mkstemp(*args, **kwargs)
    os.close(fd)
    normalized = normalize_path(filename)
    yield Path(normalized) if as_path else normalized

    try:
        os.remove(filename)
    except OSError as e:
        if e.errno != errno.ENOENT:
            raise


def get_temp_copy(path):
    """Returns a copy of the file with the same extension"""

    from tests import mkstemp

    ext = os.path.splitext(path)[-1]
    fd, filename = mkstemp(suffix=ext)
    os.close(fd)
    shutil.copy(path, filename)
    return filename


class ListWithUnused:
    """This class stores a set of elements and provides the interface to check
    if it contains an arbitrary element, and then to know if some of the
    elements stored were never accessed.

    Some tests use this class to store whitelisted/blacklisted things that
    are deemed acceptable, but would trigger those tests if they weren't
    made special cases (e.g.  UI messages that conform to a particular
    writing style, but can't be tested automatically). Since such
    whitelists reside in tests and not in the code that produces those
    special cases, it's easy to change (fix) the code and then forget to
    remove the special case from tests, leaving it there to never be used
    again.

    This class then provides a way to see if such particular element
    doesn't actually need to be in the whitelist anymore.
    """

    def __init__(self, *args):
        self.store = set(args)
        self.unused = set(args)

    def __contains__(self, item):
        self.unused.discard(item)
        return item in self.store

    def check_unused(self):
        if self.unused:
            from quodlibet import print_w

            print_w(f"ListWithUnused has unused items: {self.unused}")


def __(message):  # noqa
    """See `quodlibet._`. Avoids triggering PO scanners"""
    t = GlibTranslations()
    return t.wrap_text(t.ugettext(message))
