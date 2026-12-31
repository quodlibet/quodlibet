# Copyright 2005-2020 Joe Wreschnig, Michael Urman, Christoph Reiter,
#                     Nick Boultbee
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import os

from gi.repository import Gtk, Pango, GObject, GLib

from quodlibet import _, config, util
from quodlibet import qltk
from quodlibet.qltk.views import RCMHintedTreeView
from quodlibet.qltk.util import GSignals
from quodlibet.util import connect_obj, escape
from quodlibet.qltk import entry, add_css, set_margins
from quodlibet.qltk import Icons


class _KeyValueEditor(qltk.Window):
    """Base class for key-value edit widgets"""

    _WIDTH = 500
    _HEIGHT = 400

    def __init__(self, title, validator=None):
        super().__init__()
        set_margins(self, 12)
        self.set_title(title)
        self.set_default_size(self._WIDTH, self._HEIGHT)

        self.set_child(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6))

        t = Gtk.Grid()
        t.set_row_spacing(6)
        t.set_column_spacing(12)

        l = Gtk.Label(label=_("_Name:"))
        name = entry.UndoEntry()
        l.set_mnemonic_widget(name)
        l.set_use_underline(True)
        l.set_xalign(0.0)
        l.set_yalign(0.5)
        t.attach(l, 0, 0, 1, 1)
        name.set_hexpand(True)
        t.attach(name, 1, 0, 1, 1)

        l = Gtk.Label(label=_("_Value:"))
        self.value = entry.ValidatingEntry(validator)
        l.set_mnemonic_widget(self.value)
        l.set_use_underline(True)
        l.set_xalign(0.0)
        l.set_yalign(0.5)
        t.attach(l, 0, 1, 1, 1)
        self.value.set_hexpand(True)
        t.attach(self.value, 1, 1, 1, 1)
        add = qltk.Button(_("_Add"), Icons.LIST_ADD)
        add.set_sensitive(False)
        t.attach(add, 2, 1, 1, 1)

        self.get_child().append(t)

        # Set up the model for this widget
        self.model = Gtk.ListStore(str, str)
        self.fill_values()

        view = RCMHintedTreeView(model=self.model)
        view.set_headers_visible(False)
        view.set_reorderable(True)
        render = Gtk.CellRendererText()
        render.props.ellipsize = Pango.EllipsizeMode.END
        # CellRenderer uses xpad/ypad properties, not widget margins
        render.set_property("xpad", 3)
        render.set_property("ypad", 3)
        column = Gtk.TreeViewColumn("", render)
        column.set_cell_data_func(render, self.__cdf, None)
        view.append_column(column)

        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(view)
        sw.set_vexpand(True)
        self.get_child().append(sw)

        menu = Gtk.PopoverMenu()
        remove = qltk.MenuItem(_("_Remove"), Icons.LIST_REMOVE)
        connect_obj(remove, "activate", self.__remove, view)
        # TODO GTK4: show the Delete accel once this is a Gio.Menu
        menu.append(remove)

        bbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        rem_b = qltk.Button(_("_Remove"), Icons.LIST_REMOVE)
        rem_b.set_sensitive(False)
        bbox.append(rem_b)
        self.use_header_bar()
        close = qltk.Button(_("_Close"), Icons.WINDOW_CLOSE)
        if not self.has_close_button():
            bbox.append(close)
        else:
            bbox.set_layout(Gtk.ButtonBoxStyle.START)
        self.get_child().append(bbox)

        selection = view.get_selection()
        connect_obj(name, "activate", Gtk.Entry.grab_focus, self.value)
        self.value.connect("activate", lambda entry: add.emit("clicked"))
        self.value.connect("changed", self.__changed, [add])
        connect_obj(add, "clicked", self.__add, selection, name, self.value, self.model)
        selection.connect("changed", self.__set_text, name, self.value, rem_b)
        view.connect("popup-menu", self.__popup, menu)
        connect_obj(rem_b, "clicked", self.__remove, view)
        connect_obj(close, "clicked", qltk.Window.destroy, self)
        key_controller = Gtk.EventControllerKey()
        key_controller.connect("key-pressed", self.__view_key_press, view)
        view.add_controller(key_controller)
        connect_obj(self, "destroy", Gtk.Widget.unparent, menu)

        name.grab_focus()

    def fill_values(self):
        """Responsible for populating self.model (eg with values from disk)"""
        raise NotImplementedError

    def __view_key_press(self, controller, keyval, keycode, state, view):
        if qltk.is_accel_pressed(keyval, state, "Delete"):
            self.__remove(view)

    def __popup(self, view, menu):
        return view.popup_menu(menu, 0, GLib.CURRENT_TIME)

    def __remove(self, view):
        view.remove_selection()

    def __set_text(self, selection, name, value, remove):
        model, iter = selection.get_selected()
        remove.set_sensitive(bool(iter))
        if iter is not None:
            name.set_text(model[iter][1])
            value.set_text(model[iter][0])

    def __cdf(self, column, cell, model, iter, data):
        row = model[iter]
        content, name = row
        cell.set_property("markup", util.bold(name) + "\n" + util.monospace(content))

    def __changed(self, entry, buttons):
        for b in buttons:
            b.set_sensitive(bool(entry.get_text()))

    def __add(self, selection, name, value, model):
        value = value.get_text()
        if value:
            name = name.get_text() or value
            iter = model.append(row=[value, name])
            selection.select_iter(iter)


class CBESEditor(_KeyValueEditor):
    def __init__(self, cbes, title, validator=None):
        # Do this before calling parent constructor
        self.cbes = cbes
        super().__init__(title, validator)
        self.set_transient_for(qltk.get_top_parent(cbes))
        connect_obj(self, "destroy", self.__finish, cbes)
        self.value.set_text(cbes.get_child().get_text())

    def fill_values(self):
        for row in self.cbes.get_model():
            if row[2] is not None:
                break
            self.model.append((row[0], row[1]))

    def __finish(self, cbes):
        cbes_model = cbes.get_model()
        iter = cbes_model.get_iter_first()
        while cbes_model[iter][2] is None:
            cbes_model.remove(iter)
            iter = cbes_model.get_iter_first()
        for row in self.model:
            cbes_model.insert_before(iter, row=[row[0], row[1], None])
        cbes.write()


class StandaloneEditor(_KeyValueEditor):
    """A key-value pair editor that can be used without CBES.
    Saves to disk in a single file of the same format with suffix '.saved'
    """

    @classmethod
    def load_values(cls, filename):
        """Returns a list of tuples representing k,v pairs of the given file"""
        ret = []
        if os.path.exists(filename):
            fileobj = open(filename, encoding="utf-8")
            lines = list(fileobj.readlines())
            for i in range(len(lines) // 2):
                ret.append((lines[i * 2 + 1].strip(), lines[i * 2].strip()))
        return ret

    def __init__(self, filename, title, initial=None, validator=None):
        self.filename = filename
        self.initial = initial or []
        super().__init__(title, validator)
        connect_obj(self, "destroy", self.write, True)

    def fill_values(self):
        filename = self.filename + ".saved"
        if os.path.exists(filename):
            fileobj = open(filename, encoding="utf-8")
            lines = list(fileobj.readlines())
            lines.reverse()
            while len(lines) > 1:
                self.model.prepend(row=[lines.pop(1).strip(), lines.pop(0).strip()])
        if not len(self.model) and self.initial:
            for k, v in self.initial:
                self.model.append(row=[v.strip(), k.strip()])

    def write(self, create=True):
        """Save to a filename. If create is True, any needed parent
        directories will be created."""
        try:
            if create:
                if not os.path.isdir(os.path.dirname(self.filename)):
                    os.makedirs(os.path.dirname(self.filename))

            with open(self.filename + ".saved", "w", encoding="utf-8") as saved:
                for row in self.model:
                    saved.write(row[0] + "\n")
                    saved.write(row[1] + "\n")
        except OSError:
            pass


def clone_css_classes(src, dest):
    """Makes dest have the same css classes as src"""

    # GTK4: StyleContext.list_classes() removed - use widget methods directly
    for class_ in dest.get_css_classes():
        dest.remove_css_class(class_)
    for class_ in src.get_css_classes():
        dest.add_css_class(class_)


class ComboBoxEntrySave(Gtk.ComboBox):
    """A ComboBoxEntry that remembers the past 'count' strings entered,
    and can save itself to (and load itself from) a filename or file-like."""

    # gets emitted if the text entry changes
    # mainly to filter out model changes that don't have any effect
    __gsignals__: GSignals = {
        "text-changed": (GObject.SignalFlags.RUN_LAST, None, ()),
    }

    __models: dict[str, Gtk.TreeModel] = {}
    __last = ""

    def __init__(
        self,
        filename=None,
        initial=None,
        count=5,
        id=None,
        validator=None,
        title=None,
        edit_title=None,
    ):
        title = title or _("Saved Values")
        edit_title = edit_title or _("Edit saved values…")
        initial = initial if initial is not None else []
        self.count = count
        self.filename = filename
        id = filename or id

        try:
            model = self.__models[id]
        except KeyError:
            model = type(self).__models[id] = Gtk.ListStore(str, str, str)

        super().__init__(model=model, entry_text_column=0, has_entry=True)
        self.clear()

        render = Gtk.CellRendererPixbuf()
        self.pack_start(render, False)
        self.add_attribute(render, "icon-name", 2)

        render = Gtk.CellRendererText()
        # GTK4: ComboBox.prepend() removed - use pack_start() instead
        self.pack_start(render, True)
        self.add_attribute(render, "text", 1)

        self.set_row_separator_func(self.__separator_func, None)

        if not len(model):
            self.__fill(filename, initial, edit_title)

        old_entry = self.get_child()
        new_entry = entry.ValidatingEntry(validator)
        clone_css_classes(old_entry, new_entry)
        use_mono = config.getboolean("settings", "monospace_query")
        font = "font-family: monospace; " if use_mono else ""
        size = escape(config.gettext("settings", "query_font_size"))
        add_css(new_entry, f"entry {{ {font} font-size: {size}; }}")
        self.set_child(new_entry)
        # When the entry is replaced, GTK adds a blank one of its own too
        spare = new_entry.get_next_sibling()
        if isinstance(spare, Gtk.Entry):
            spare.get_parent().remove(spare)
        if validator:
            # Call once more to ensure correct theme colours
            GLib.idle_add(new_entry._set_color, None, validator)

        connect_obj(self, "destroy", self.set_model, None)
        connect_obj(self, "changed", self.__changed, model, validator, title)

    def enable_clear_button(self):
        self.get_child().enable_clear_button()

    def __changed(self, model, validator, title):
        iter = self.get_active_iter()
        if iter:
            if model[iter][2]:
                self.get_child().set_text(self.__last)
                win = CBESEditor(self, title, validator)
                win.show()
                self.set_active(-1)
            else:
                self.__focus_entry()
        new = self.get_child().get_text()
        if new != self.__last:
            self.emit("text-changed")
        self.__last = new

    def __focus_entry(self):
        entry = self.get_child()
        entry.grab_focus()
        # GTK4 moved ::move-cursor to the Gtk.Text inside the entry
        entry.set_position(-1)

    def __fill(
        self, filename: str | os.PathLike, initial: list[str] | None, edit_title: str
    ) -> None:
        initial = initial or []

        model = self.get_model()
        model.append(row=["", edit_title, Icons.DOCUMENT_PROPERTIES])
        model.append(row=[None, None, None])

        if filename is None:
            return

        saved_ = str(filename) + ".saved"
        if os.path.exists(saved_):
            with open(saved_, encoding="utf-8") as fileobj:
                lines = list(fileobj.readlines())
            lines.reverse()
            while len(lines) > 1:
                model.prepend(row=[lines.pop(1).strip(), lines.pop(0).strip(), None])

        if os.path.exists(filename):
            with open(filename, encoding="utf-8") as fileobj:
                for line in fileobj.readlines():
                    line = line.strip()
                    model.append(row=[line, line, None])

        for c in initial:
            model.append(row=[c, c, None])

        self.__shorten()

    def __separator_func(self, model, iter, userdata):
        return model[iter][1] is None

    def __shorten(self):
        model = self.get_model()
        for row in model:
            if row[0] is None:
                offset = row.path.get_indices()[0] + 1
                break
        to_remove = (len(model) - offset) - self.count
        while to_remove > 0:
            model.remove(model.get_iter((len(model) - 1,)))
            to_remove -= 1

    def write(self, filename=None, create=True):
        """Save to a filename. If create is True, any needed parent
        directories will be created."""
        if filename is None:
            filename = self.filename
        try:
            if create:
                if not os.path.isdir(os.path.dirname(filename)):
                    os.makedirs(os.path.dirname(filename))

            with open(filename + ".saved", "w", encoding="utf-8") as saved:
                with open(filename, "w", encoding="utf-8") as memory:
                    target = saved
                    for row in self.get_model():
                        if row[0] is None:
                            target = memory
                        elif row[2] is None:
                            target.write(row[0] + "\n")
                            if target is saved:
                                target.write(row[1] + "\n")
        except OSError:
            pass

    def __remove_if_present(self, text):
        # Removes an item from the list if it's present in the remembered
        # values, or returns true if it's in the saved values.
        removable = False
        model = self.get_model()
        for row in model:
            if row[0] is None:
                # Not found in the saved values, so if we find it from now
                # on, remove it and return false.
                removable = True
            elif row[2] is None and row[0] == text:
                # Found the value, and it's not the magic value -- remove
                # it if necessary, and return whether or not to continue.
                if removable:
                    model.remove(row.iter)
                return not removable
        return None

    def prepend_text(self, text):
        # If we find the value in the saved values, don't prepend it.
        if self.__remove_if_present(text):
            return

        model = self.get_model()
        for row in model:
            if row[0] is None:
                model.insert_after(row.iter, row=[text, text, None])
                break
        self.__shorten()
