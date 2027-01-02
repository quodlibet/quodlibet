# Copyright 2004-2017 Joe Wreschnig, Michael Urman, Iñigo Serna,
#                     Christoph Reiter, Nick Boultbee, Simonas Kazlauskas
#           2018-2019 Fredrik Strupe
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from gi.repository import Gtk, GLib, Gdk, GdkPixbuf, Gio, GObject, Graphene
from quodlibet.fsn import fsnative

from quodlibet import qltk
from quodlibet import app
from quodlibet.util import thumbnails, print_w
from quodlibet.qltk.image import (
    pixbuf_from_file,
    calc_scale_size,
    scale,
    add_border_widget,
)


# TODO: neater way of managing dependency on this particular plugin
ALBUM_ART_PLUGIN_ID = "Download Album Art"


class BigCenteredImage(qltk.Window):
    """Load an image and display it, scaling it down to the parent window size."""

    def __init__(self, title, fileobj, parent, scale=0.5):
        super().__init__()
        # A bare frame, as the GTK3 popup window was
        self.set_decorated(False)

        assert parent
        parent = qltk.get_top_parent(parent)
        self.set_transient_for(parent)

        # If image fails to set, abort construction.
        if not self.set_image(fileobj, parent, scale):
            return

        event_box = Gtk.Box()
        event_box.append(self.__image)

        frame = Gtk.Frame()
        frame.set_child(event_box)

        self.set_child(frame)

        click = Gtk.GestureClick()
        click.connect("pressed", self.__destroy)
        event_box.add_controller(click)

        key = Gtk.EventControllerKey()
        key.connect("key-pressed", self.__destroy)
        event_box.add_controller(key)

    def set_image(self, file, parent, scale=0.5):
        scale_factor = self.get_scale_factor()

        (width, height) = self.__calculate_screen_width(parent, scale)

        pixbuf = None
        try:
            pixbuf = pixbuf_from_file(file, (width, height), scale_factor)
        except GLib.GError:
            return False

        # failed to load, abort
        if not pixbuf:
            return False

        # Picture, not Image: an Image draws its paintable at icon size
        texture = Gdk.Texture.new_for_pixbuf(pixbuf)
        self.__image = Gtk.Picture.new_for_paintable(texture)
        self.__image.set_can_shrink(False)

        return True

    def __calculate_screen_width(self, parent, scale=0.5):
        width, height = parent.get_width(), parent.get_height()
        # Fall back to a reasonable default if the window is not yet realized
        if width <= 0:
            width = 800
        if height <= 0:
            height = 600
        width = int(width * scale)
        height = int(height * scale)
        return (width, height)

    def __destroy(self, *args):
        self.destroy()


def get_no_cover_pixbuf(width, height, scale_factor=1):
    """A no-cover pixbuf at maximum width x height"""

    # win32 workaround: https://bugzilla.gnome.org/show_bug.cgi?id=721062

    width *= scale_factor
    height *= scale_factor

    size = max(width, height)
    display = Gdk.Display.get_default()
    if display is None:
        return None
    theme = Gtk.IconTheme.get_for_display(display)
    icon_paintable = theme.lookup_icon(
        "quodlibet-missing-cover",
        None,  # fallbacks
        size,
        scale_factor,
        Gtk.TextDirection.NONE,
        0,  # flags
    )
    if icon_paintable is None:
        return None

    # GTK4: IconPaintable.get_file() returns Gio.File, not filename string
    icon_file = icon_paintable.get_file()
    if icon_file is None:
        return None

    filename = icon_file.get_path()
    try:
        return GdkPixbuf.Pixbuf.new_from_file_at_size(filename, width, height)
    except GLib.GError:
        return None


class ResizeImage(qltk.Destroyable, Gtk.Widget):
    MAX_SIZE = 128
    """Largest a resizing cover will grow to, however tall its row gets"""

    def __init__(self, resize=False, size=1):
        super().__init__()
        self._dirty = True
        self._path = None
        self._file = None
        self._pixbuf = None
        self._no_cover = None
        self._size = size
        self._resize = resize

    def set_file(self, fileobj):
        if fileobj is None:
            path = None
        else:
            path = fileobj.name
            assert isinstance(path, fsnative)

        # XXX: Don't reload if the file path is the same.
        # Could prevent updates if fileobj.name isn't defined
        if self._path == path:
            return

        self._file = fileobj
        self._path = path
        self._dirty = True
        self.queue_resize()

    def _get_pixbuf(self):
        if not self._dirty:
            return self._pixbuf
        self._dirty = False

        max_size = 256 * self.get_scale_factor()

        self._pixbuf = None
        if self._file:
            self._pixbuf = thumbnails.get_thumbnail_from_file(
                self._file, (max_size, max_size)
            )

        if not self._pixbuf:
            self._pixbuf = get_no_cover_pixbuf(max_size, max_size)

        return self._pixbuf

    def _get_size(self, max_width, max_height):
        pixbuf = self._get_pixbuf()
        if not pixbuf:
            return 0, 0
        width, height = pixbuf.get_width(), pixbuf.get_height()
        return calc_scale_size((max_width, max_height), (width, height))

    def do_get_request_mode(self):
        if self._resize:
            return Gtk.SizeRequestMode.WIDTH_FOR_HEIGHT
        return Gtk.SizeRequestMode.CONSTANT_SIZE

    def do_measure(self, orientation, for_size):
        if self._resize:
            # Follow the row height, but only so far: the song info wraps in a
            # narrow window, and without a cap the cover chases it and grows
            if orientation == Gtk.Orientation.HORIZONTAL and for_size > 0:
                width, _height = self._get_size(300, min(for_size, self.MAX_SIZE))
                return (width, width, -1, -1)
            return (0, 0, -1, -1)

        width, height = self._get_size(self._size, self._size)
        size = width if orientation == Gtk.Orientation.HORIZONTAL else height
        return (size, size, -1, -1)

    def do_snapshot(self, snapshot):
        pixbuf = self._get_pixbuf()
        if not pixbuf:
            return

        width = self.get_width()
        height = self.get_height()
        if self._resize:
            width = min(width, self.MAX_SIZE)
            height = min(height, self.MAX_SIZE)
        scale_factor = self.get_scale_factor()
        dev_width = width * scale_factor
        dev_height = height * scale_factor

        if self._path:
            if dev_width < (2 * scale_factor) or dev_height < (2 * scale_factor):
                return
            pixbuf = scale(
                pixbuf, (dev_width - 2 * scale_factor, dev_height - 2 * scale_factor)
            )
            pixbuf = add_border_widget(pixbuf, self)
        else:
            pixbuf = scale(pixbuf, (dev_width, dev_height))

        if not pixbuf:
            print_w(f"Failed to scale pixbuf for {self._path}")
            return

        texture = Gdk.Texture.new_for_pixbuf(pixbuf)
        # Centre the (aspect-preserved) cover within the allocation.
        tex_w = texture.get_width() / scale_factor
        tex_h = texture.get_height() / scale_factor
        x = (self.get_width() - tex_w) / 2
        y = (self.get_height() - tex_h) / 2
        rect = Graphene.Rect().init(x, y, tex_w, tex_h)
        snapshot.append_texture(texture, rect)


class CoverImage(qltk.Destroyable, Gtk.Box):
    __gsignals__ = {
        # We do not necessarily display cover at the same instant this widget
        # is created or set_song is called. This signal allows callers know
        # when the cover is visible for sure. The signal argument tells whether
        # cover shown is not the fallback image.
        "cover-visible": (GObject.SignalFlags.RUN_LAST, None, (bool,))
    }

    def __init__(self, resize=False, size=70, song=None):
        super().__init__()
        self.__song = None
        self.__file = None
        self.__current_bci = None
        self.__cancellable = None
        self._scale = 0.9

        self.append(ResizeImage(resize, size))
        click = Gtk.GestureClick()
        click.connect("pressed", self.__album_clicked)
        self.add_controller(click)
        self.set_song(song)

    def set_image(self, _file):
        if _file is not None and not _file.name:
            print_w("Got file which is not in the filesystem!")
        self.__file = _file
        self.get_first_child().set_file(_file)

    def set_song(self, song):
        self.__song = song
        self.set_image(None)
        if self.__cancellable:
            self.__cancellable.cancel()
        cancellable = self.__cancellable = Gio.Cancellable()

        if song:

            def cb(success, result):
                if success:
                    try:
                        self.set_image(result)
                        self.emit("cover-visible", success)
                        self.update_bci(result)
                        # If this widget is already 'destroyed', we will get
                        # following error.
                    except AttributeError:
                        pass
                else:
                    self.update_bci(None)

            app.cover_manager.acquire_cover(cb, cancellable, song)

    def refresh(self):
        self.set_song(self.__song)

    def update_bci(self, albumfile):
        # If there's a big image displaying, it should update.
        if self.__current_bci is not None:
            self.__current_bci.destroy()
            if albumfile:
                if self._scale:
                    self.__show_cover(self.__song, self._scale)
                else:
                    self.__show_cover(self.__song)

    def __nonzero__(self):
        return bool(self.__file)

    def __reset_bci(self, bci):
        self.__current_bci = None

    def __album_clicked(self, gesture, n_press, x, y):
        song = self.__song
        if not song:
            return

        if gesture.get_current_button() == Gdk.BUTTON_MIDDLE:
            return

        self.__show_cover(song, scale=self._scale)

    def __show_cover(self, song, scale=0.5):
        """Show the cover as a detached BigCenteredImage.
        If one is already showing, destroy it instead
        If there is no image, run the AlbumArt plugin
        """
        if not self.__file and song.is_file:
            from quodlibet.qltk.songsmenu import SongsMenu
            from quodlibet import app

            SongsMenu.plugins.handle(
                ALBUM_ART_PLUGIN_ID, app.library, qltk.get_top_parent(self), [song]
            )

            return True

        if self.__current_bci is not None:
            # We're displaying it; destroy it.
            self.__current_bci.destroy()
            return True

        if not self.__file:
            return False

        try:
            self.__current_bci = BigCenteredImage(
                song.comma("album"), self.__file, parent=self, scale=scale
            )
        except GLib.GError:  # reload in case the image file is gone
            self.refresh()
        else:
            self.__current_bci.show()
            self.__current_bci.connect("destroy", self.__reset_bci)

        return True
