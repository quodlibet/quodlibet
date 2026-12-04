# Copyright 2004-2005 Joe Wreschnig, Michael Urman, Iñigo Serna
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import os

from gi.repository import GLib, Gtk, GObject, Pango
from quodlibet.fsn import fsnative

from quodlibet import ngettext, _
from quodlibet import config
from quodlibet import formats
from quodlibet import qltk
from quodlibet import app

from quodlibet.qltk.appwindow import AppWindow
from quodlibet.formats import AudioFileError
from quodlibet.plugins import PluginManager
from quodlibet.qltk.delete import trash_files, TrashMenuItem
from quodlibet.qltk.edittags import EditTags
from quodlibet.qltk.filesel import MainFileSelector
from quodlibet.qltk.pluginwin import PluginWindow
from quodlibet.qltk.renamefiles import RenameFiles
from quodlibet.qltk.tagsfrompath import TagsFromPath
from quodlibet.qltk.tracknumbers import TrackNumbers
from quodlibet.qltk.menubutton import MenuButton
from quodlibet.qltk.about import AboutDialog
from quodlibet.qltk.songsmenu import SongsMenuPluginHandler
from quodlibet.qltk.x import (
    Align,
    SeparatorMenuItem,
    ConfigRHPaned,
    SymbolicIconImage,
    MenuItem,
)
from quodlibet.qltk.window import PersistentWindowMixin, Window
from quodlibet.qltk.msg import CancelRevertSave
from quodlibet.qltk.notif import StatusBar, TaskController
from quodlibet.qltk.prefs import PreferencesWindow as QLPreferencesWindow
from quodlibet.qltk import Icons, set_margins
from quodlibet.util.i18n import numeric_phrase
from quodlibet.util.path import mtime, normalize_path
from quodlibet.util import connect_obj, connect_destroy, format_int_locale
from quodlibet.update import UpdateDialog


class ExFalsoWindow(Window, PersistentWindowMixin, AppWindow):
    __gsignals__ = {
        "changed": (GObject.SignalFlags.RUN_LAST, None, (object,)),
    }

    pm = SongsMenuPluginHandler()

    @classmethod
    def init_plugins(cls):
        PluginManager.instance.register_handler(cls.pm)

    def __init__(self, library, dir=None):
        super().__init__(dialog=False)
        self.set_title("Ex Falso")
        self.set_default_size(750, 475)
        self.enable_window_tracking("exfalso")

        self.__library = library

        hp = ConfigRHPaned("memory", "exfalso_paned_position", 1.0)
        set_margins(hp, 0)
        hp.set_position(250)
        hp.show()
        self.set_child(hp)

        vb = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
        )

        bbox = Gtk.Box(spacing=6)

        def prefs_cb(*args):
            window = PreferencesWindow(self)
            window.show()

        def plugin_window_cb(*args):
            window = PluginWindow(self)
            window.show()

        def about_cb(*args):
            about = AboutDialog(self, app)
            about.present()

        def update_cb(*args):
            d = UpdateDialog(self)
            d.run()
            # GTK4: destroy() removed - d cleaned up automatically

        menu = Gtk.PopoverMenu()

        about_item = MenuItem(_("_About"), Icons.HELP_ABOUT)
        about_item.connect("activate", about_cb)
        menu.append(about_item)

        check_item = MenuItem(_("_Check for Updates…"), Icons.NETWORK_SERVER)
        check_item.connect("activate", update_cb)
        menu.append(check_item)

        menu.append(SeparatorMenuItem())

        plugin_item = MenuItem(_("_Plugins"), Icons.SYSTEM_RUN)
        plugin_item.connect("activate", plugin_window_cb)
        menu.append(plugin_item)

        pref_item = MenuItem(_("_Preferences"), Icons.PREFERENCES_SYSTEM)
        pref_item.connect("activate", prefs_cb)
        menu.append(pref_item)

        menu_button = MenuButton(
            SymbolicIconImage(Icons.OPEN_MENU, Gtk.IconSize.LARGE),
            arrow=True,
            down=False,
        )
        menu_button.set_menu(menu)
        bbox.append(menu_button)

        statusbox = StatusBarBox()
        self.statusbar = statusbox.statusbar

        bbox.append(statusbox)

        l = Gtk.Label()
        l.set_xalign(1.0)
        l.set_yalign(0.5)
        l.set_ellipsize(Pango.EllipsizeMode.END)
        bbox.append(l)

        self._fs = fs = MainFileSelector()

        vb.append(fs)
        vb.append(Align(bbox, border=6))

        hp.set_start_child(vb)
        hp.set_resize_start_child(True)
        hp.set_shrink_start_child(False)

        nb = qltk.Notebook()
        nb.props.scrollable = True
        nb.show()
        for Page in [EditTags, TagsFromPath, RenameFiles, TrackNumbers]:
            page = Page(self, self.__library)
            page.show()
            nb.append_page(page)
        hp.set_end_child(nb)
        hp.set_resize_end_child(True)
        hp.set_shrink_end_child(False)
        fs.connect("changed", self.__changed, l)
        if dir:
            fs.go_to(dir)

        connect_destroy(self.__library, "changed", self.__library_changed, fs)

        self.__save = None
        connect_obj(self, "changed", self.set_pending, None)
        for sw in (fs.get_start_child(), fs.get_end_child()):
            click = Gtk.GestureClick(button=0)
            click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            click.connect("pressed", self.__pre_selection_clicked, fs, nb)
            sw.get_child().add_controller(click)
            focus = Gtk.EventControllerFocus()
            focus.connect("enter", lambda *_: self.__pre_selection_changed(fs, nb))
            sw.get_child().add_controller(focus)
        fs.get_end_child().get_child().connect("popup-menu", self.__popup_menu, fs)
        self.emit("changed", [])

        self.get_child().show()

        def quit(*args):
            self.destroy()
            return True

        shortcuts = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)
        shortcuts.add_shortcut(
            Gtk.Shortcut(
                trigger=Gtk.ShortcutTrigger.parse_string("<Primary>Q"),
                action=Gtk.CallbackAction.new(quit),
            )
        )
        self.add_controller(shortcuts)

        # macOS native menu integration is not currently supported in GTK4;
        # keep a placeholder so set_as_osx_window() has something to pass.
        self._dummy_osx_menu_bar = Gtk.Box()
        self._dummy_osx_menu_bar.set_visible(False)
        vb.append(self._dummy_osx_menu_bar)

    def __library_changed(self, library, songs, fs):
        fs.rescan()

    def set_as_osx_window(self, osx_app):
        osx_app.set_menu_bar(self._dummy_osx_menu_bar)

    def get_is_persistent(self):
        return False

    def open_file(self, filename):
        assert isinstance(filename, fsnative)

        if not os.path.isdir(filename):
            return False

        self._fs.go_to(filename)
        return None

    def set_pending(self, button, *excess):
        self.__save = button

    def __pre_selection_clicked(self, gesture, n_press, x, y, fs, nb):
        if self.__pre_selection_changed(fs, nb):
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)

    def __pre_selection_changed(self, fs, nb):
        if self.__save:
            resp = CancelRevertSave(self).run()
            if resp == Gtk.ResponseType.YES:
                self.__save.emit("clicked")
            elif resp == Gtk.ResponseType.NO:
                fs.rescan()
            else:
                nb.grab_focus()
                return True  # cancel or closed
        return False

    def __popup_menu(self, view, fs):
        # get all songs for the selection
        filenames = [
            normalize_path(f, canonicalise=True) for f in fs.get_selected_paths()
        ]
        maybe_songs = [self.__library.get(f) for f in filenames]
        songs = [s for s in maybe_songs if s]

        if songs:
            menu = self.pm.menu(self.__library, songs)
            if menu is None:
                menu = Gtk.PopoverMenu()
            else:
                menu.prepend(SeparatorMenuItem())
        else:
            menu = Gtk.PopoverMenu()

        b = TrashMenuItem()
        b.connect("activate", self.__delete, filenames, fs)
        menu.prepend(b)
        return view.popup_menu(menu, 0, GLib.CURRENT_TIME)

    def __delete(self, item, paths, fs):
        trash_files(self, paths)
        fs.rescan()

    def __changed(self, selector, selection, label):
        model, rows = selection.get_selected_rows()
        files = []

        if len(rows) < 2:
            count = len(model or [])
        else:
            count = len(rows)
        label.set_text(numeric_phrase("%d song", "%d songs", count))

        for row in rows:
            filename = model[row][0]
            if not os.path.exists(filename):
                pass
            elif filename in self.__library:
                song = self.__library[filename]
                if song("~#mtime") + 1.0 < mtime(filename):
                    try:
                        song.reload()
                    except AudioFileError:
                        pass
                files.append(song)
            else:
                files.append(formats.MusicFile(filename))
        files = list(filter(None, files))
        if len(files) == 0:
            self.set_title("Ex Falso")
        elif len(files) == 1:
            self.set_title("{} - Ex Falso".format(files[0].comma("title")))
        else:
            params = {
                "title": files[0].comma("title"),
                "count": format_int_locale(len(files) - 1),
            }
            self.set_title(
                "%s - Ex Falso"
                % (
                    ngettext(
                        "%(title)s and %(count)s more",
                        "%(title)s and %(count)s more",
                        len(files) - 1,
                    )
                    % params
                )
            )
        self.__library.add(files)
        self.emit("changed", files)


class PreferencesWindow(QLPreferencesWindow):
    def __init__(self, parent):
        if self.is_not_unique():
            return
        super().__init__(parent, all_pages=False)
        # Seems nicer when there's only one page
        self.set_resizable(True)
        self.set_title(_("Ex Falso Preferences"))

    def __destroy(self):
        config.save()


class StatusBarBox(Gtk.Box):
    def __init__(self):
        super().__init__(spacing=6)
        self.statusbar = StatusBar(TaskController.default_instance)
        self.append(self.statusbar)
