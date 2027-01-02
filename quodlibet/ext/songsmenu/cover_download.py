# Copyright 2018-2023 Nick Boultbee
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import operator
import os
import shutil
from functools import reduce
from collections.abc import Iterable

from gi.repository import GObject, Gtk, Gdk, Gio, GLib, Soup, GdkPixbuf

from quodlibet import _, app, print_d, print_w, util
from quodlibet import qltk
from quodlibet.formats import AudioFile
from quodlibet.fsn import path2fsn
from quodlibet.pattern import ArbitraryExtensionFileFromPattern, Pattern
from quodlibet.plugins import PluginConfig, ConfProp, IntConfProp, BoolConfProp
from quodlibet.plugins.songshelpers import any_song, is_a_file
from quodlibet.plugins.songsmenu import SongsMenuPlugin
from quodlibet.qltk import Icons, get_children, set_margins
from quodlibet.qltk.paned import Paned
from quodlibet.qltk.window import PersistentWindowMixin
from quodlibet.util import format_size, escape
from quodlibet.util.cover import CoverManager
from quodlibet.util.cover.manager import CoverData
from quodlibet.util.http import download

_FULL_PAT = "<albumartist|<albumartist>|<artist>><album| - <album>| - <title>>"
SAVE_PATTERNS = [
    "folder",
    "cover",
    _FULL_PAT,
    f"{_FULL_PAT} - front",
    f"{_FULL_PAT} - back",
]

IMAGE_EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
}


class DownloadCoverArt(SongsMenuPlugin):
    """Download and save album (cover) art from a variety of sources"""

    PLUGIN_ID = "Download Cover Art"
    PLUGIN_NAME = _("Download Cover Art")
    PLUGIN_DESC = _(
        "Downloads high-quality album covers using Quod Libet cover plugins."
    )
    PLUGIN_ICON = Icons.INSERT_IMAGE
    REQUIRES_ACTION = True

    plugin_handles = any_song(lambda song: song("album") and is_a_file(song))

    def plugin_album(self, songs):
        manager = app.cover_manager
        if not (songs and songs[0]("album")):
            return
        dialog = CoverArtWindow(songs, manager, Config())
        ret = dialog.run()
        if ret == Gtk.ResponseType.APPLY:
            manager.cover_changed(songs)
        dialog.close()


class Config:
    plugin_config = PluginConfig(DownloadCoverArt.PLUGIN_ID.replace(" ", "_"))
    preview_size = IntConfProp(plugin_config, "preview_size", 500)
    save_pattern = ConfProp(plugin_config, "save_pattern", "folder.%(ext)")
    over_scale = BoolConfProp(plugin_config, "preview_over_scale", True)
    re_encode = BoolConfProp(plugin_config, "re_encode", False)
    jpg_quality = IntConfProp(plugin_config, "jpeg_quality", 95)


class ResizeWebImage(Gtk.Picture):
    """A resizeable widget that can receive loaded images, and save them"""

    __gsignals__ = {
        # The content-type, size (in bytes) and properties of a cover
        # once discovered
        "info-known": (GObject.SignalFlags.RUN_LAST, None, (str, int, object)),
        "failed": (GObject.SignalFlags.RUN_LAST, None, (str,)),
    }

    def __init__(self, url, config: Config, cancellable=None):
        super().__init__()
        self.config = config
        self.url = url
        self.cancellable = cancellable
        self.message = msg = Soup.Message.new("GET", self.url)
        self._content_type = None
        self._original = None
        download(
            msg,
            cancellable,
            self._sent,
            None,
            failure_callback=lambda *args: self.emit("failed", self.url),
        )
        self.set_size_request(config.preview_size, config.preview_size)
        self._pixbuf = None

    @property
    def loaded(self) -> bool:
        return self._pixbuf is not None

    @property
    def extension(self):
        return (
            "jpg"
            if self.config.re_encode
            else IMAGE_EXTENSIONS.get(self._content_type, "jpg")
        )

    def _sent(self, msg, result, data):
        headers = self.message.get_response_headers()
        self.size = int(headers.get_content_length())
        self._content_type = headers.get_content_type()[0]
        self._original = result
        try:
            loader = GdkPixbuf.PixbufLoader()
        except GLib.GError as e:
            print_w(f"Couldn't create GdkPixbuf ({e})")
        else:
            loader.write(result)
            loader.close()
            self._pixbuf = loader.get_pixbuf()
            self.emit("info-known", self._content_type, self.size, self._pixbuf.props)
            self.resize()
            self.queue_draw()

    def resize(self, new_size=None):
        if not self._pixbuf:
            return
        if new_size:
            self.config.preview_size = new_size
        else:
            new_size = self.config.preview_size
        props = self._pixbuf.props
        if not self.config.over_scale:
            new_size = min(props.width, props.height, new_size)
        resized = self._pixbuf.scale_simple(
            new_size, new_size, GdkPixbuf.InterpType.BILINEAR
        )
        self.set_paintable(Gdk.Texture.new_for_pixbuf(resized))
        self.set_size_request(new_size, new_size)

    def save_image(self, fsn):
        fsn = path2fsn(fsn)
        if self.config.re_encode:
            quality = str(self.config.jpg_quality)
            print_d(f"Converting image to JPEG @ {quality}%")
            ret = self._pixbuf.savev(fsn, "jpeg", ["quality"], [quality])
            if not ret:
                raise OSError(f"Couldn't save to {fsn}")
        else:
            print_d(f"Saving original image to {fsn}")
            with open(fsn, "wb") as f:
                f.write(self._original)


class CoverArtWindow(qltk.Dialog, PersistentWindowMixin):
    SIZES = {
        300: _("Small"),
        500: _("Classic"),
        600: _("Large"),
        720: _("HD"),
        1080: _("Full HD"),
        1600: _("WQXGA"),
        2160: _("4K UHD"),
    }
    DEFAULT_SIZE = list(SIZES.keys())[0]

    def __init__(
        self,
        songs: Iterable[AudioFile],
        manager: CoverManager,
        config: Config,
        headless: bool = False,
        **kwargs,
    ):
        super().__init__(title=_("Cover Art Download"), use_header_bar=True, **kwargs)
        self.set_default_size(1400, 720)
        id_ = DownloadCoverArt.PLUGIN_ID.lower().replace(" ", "_")
        self.enable_window_tracking(id_)
        self.config = config
        self.headless = headless
        self.flow_box = box = Gtk.FlowBox()
        self.model = Gio.ListStore()
        self.songs = songs
        self._groups = {}
        self.button: Gtk.Button = None

        box.set_valign(Gtk.Align.START)
        box.set_max_children_per_line(4)
        box.connect("selected-children-changed", self._update_save_button)

        paned = Paned(orientation=Gtk.Orientation.VERTICAL)
        paned.ensure_wide_handle()
        sw = Gtk.ScrolledWindow()
        sw.set_child(self.flow_box)

        paned.set_start_child(sw)
        paned.set_resize_start_child(True)
        paned.set_shrink_start_child(True)
        paned.set_end_child(self.create_options())

        paned.set_resize_end_child(False)

        paned.set_shrink_end_child(False)
        paned.set_vexpand(True)
        self.get_content_area().prepend(paned)

        self._manager = manager
        self._manager_sigs = [
            manager.connect("covers-found", self._covers_found),
            manager.connect("searches-complete", self._finished),
        ]
        self._cancellable = cancellable = Gio.Cancellable()
        # As a Dialog, ::destroy alone isn't reliable while Python holds a reference
        self.connect("close-request", self._cleanup)
        self.connect("destroy", self._cleanup)

        # Do the search
        self._groups = manager.search_cover(cancellable, songs)

    def _cleanup(self, _window):
        print_d("Cancelling remaining requests...")
        self._cancellable.cancel()
        for sig in self._manager_sigs:
            self._manager.disconnect(sig)
        self._manager_sigs = []
        return Gdk.EVENT_PROPAGATE

    def _image_failed(self, _view, message: str, widget: Gtk.Widget):
        print_d(f"Failed downloading image ({message}), removing result.")
        # FlowBox creates a hidden child on addition
        self.flow_box.remove(widget.get_parent())

    def _create_item_widget(self, item):
        def update(img, content_type, size, props, item, frame):
            format = IMAGE_EXTENSIONS.get(content_type, content_type).upper()
            source = escape(item.source)
            text = (
                f"{source} - {format}, "
                f"{props.width} x {props.height}, "
                f"{util.bold(format_size(size))}"
            )
            frame.get_label_widget().set_markup(text)
            frame.get_child().set_reveal_child(True)
            self._update_save_button()

        img = ResizeWebImage(item.url, config=self.config)
        text = _("Loading %(source)s - %(dimensions)s…") % {
            "source": item.source,
            "dimensions": item.dimensions,
        }
        frame = Gtk.Frame.new(text)
        set_margins(img, 12)
        set_margins(frame, 12)
        img.connect("info-known", update, item, frame)
        img.connect("failed", self._image_failed, frame)
        reveal = Gtk.Revealer()
        reveal.set_reveal_child(False)
        reveal.props.transition_duration = 800
        reveal.props.transition_type = Gtk.RevealerTransitionType.CROSSFADE

        reveal.set_child(img)
        frame.set_child(reveal)
        frame.set_label_align(0.5)
        click = Gtk.GestureClick()
        click.connect("pressed", self._on_click)
        reveal.add_controller(click)
        return frame

    def _on_click(self, gesture, n_press, x, y):
        if n_press == 2:
            self.__save(None)
            self.close()

    def _filenames(self, pat_text, ext, full_path=False) -> list[str]:
        def fn_for(song):
            pat = ArbitraryExtensionFileFromPattern(f"{pat_text}.{ext}")
            fn = pat.format(song)
            return os.path.join(song("~dirname"), fn) if full_path else fn

        return sorted({fn_for(song) for song in self.songs})

    def _covers_found(self, manager, provider, results):
        if not results:
            print_d(f"No results from {provider}")
            return
        for result in results:
            self.model.append(result)
            self.flow_box.insert(self._create_item_widget(result), 0)

    def _finished(self, manager, results):
        if not any(results.values()):
            print_w(f"Nothing found from {len(self._groups)} provider(s)")

            self.button.set_sensitive(False)
            if not self.headless:
                self._quit(results)

    def _quit(self, results):
        pat = Pattern("<albumartist|<albumartist>|<artist>> - <album>")
        group_songs = [
            songs for group in self._groups.values() for songs in group.values()
        ]
        texts = {pat.format(s) for s in reduce(operator.concat, group_songs, [])}
        albums = "\n".join(texts)
        providers = ", ".join({manager.name for manager in results.keys()})
        data = {"albums": util.italic(albums), "providers": util.monospace(providers)}
        markup = (
            _(
                "Nothing found for albums:\n%(albums)s.\n\n"
                "Providers used:\n%(providers)s"
            )
            % data
        )
        dialog = qltk.Message(
            Gtk.MessageType.INFO,
            parent=self,
            title=_("No covers found"),
            description=markup,
            escape_desc=False,
        )
        dialog.run()
        self.close()

    @staticmethod
    def _image_from_child(child):
        # Ugh, horrible
        return child.get_child().get_child().get_child()

    def create_options(self):
        frame = Gtk.Frame(label=_("Options"))
        hbox = Gtk.Box(spacing=12)
        sizes = self.SIZES.keys()
        slider = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, min(sizes), max(sizes), 100
        )
        for size, name in self.SIZES.items():
            slider.add_mark(size, Gtk.PositionType.BOTTOM, name)
        slider.set_show_fill_level(False)
        slider.set_value(self.config.preview_size)

        def format_dims(_slider, value):
            size = int(value)
            return _("%(size)d ✕ %(size)d px") % {"size": size}

        def slider_changed(_slider):
            new_size = slider.get_value()
            try:
                for child in get_children(self.flow_box):
                    img = self._image_from_child(child)
                    img.resize(new_size)
            except AttributeError as e:
                print_w(f"Couldn't set picture size(s) ({e})")

        slider.set_draw_value(True)
        slider.set_format_value_func(format_dims)
        slider.connect("value-changed", slider_changed)
        label = Gtk.Label(label=_("Preview size"))
        label.set_mnemonic_widget(slider)
        hbox.append(label)
        slider.set_hexpand(True)
        hbox.append(slider)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        set_margins(vbox, 12)
        vbox.append(hbox)

        def create_save_box():
            hbox = Gtk.Box(spacing=12)
            label = Gtk.Label(label=_("Save destination"))
            hbox.append(label)
            patterns = Gtk.StringList.new(SAVE_PATTERNS)
            save_filename = Gtk.DropDown(model=patterns)
            label.set_mnemonic_widget(save_filename)

            def setup(factory, item):
                item.set_child(Gtk.Label(xalign=0))

            def bind(factory, item):
                ext = "jpg" if self.config.re_encode else "*"
                text = self._filenames(item.get_item().get_string(), ext)[0]
                item.get_child().set_markup(util.monospace(text))

            factory = Gtk.SignalListItemFactory()
            factory.connect("setup", setup)
            factory.connect("bind", bind)
            save_filename.set_factory(factory)

            pattern = self.config.save_pattern
            save_filename.set_selected(
                SAVE_PATTERNS.index(pattern)
                if pattern in SAVE_PATTERNS
                else Gtk.INVALID_LIST_POSITION
            )

            def selected(dropdown, _pspec):
                pos = dropdown.get_selected()
                if pos != Gtk.INVALID_LIST_POSITION:
                    self.config.save_pattern = SAVE_PATTERNS[pos]

            save_filename.connect("notify::selected", selected)
            hbox.append(save_filename)
            create_ccb = self.config.plugin_config.ConfigCheckButton
            tooltip = _(
                "If not already a JPEG, convert the image to "
                "a high-quality JPEG of the same size"
            )
            re_encode = create_ccb(
                _("Save as JPEG"), "re_encode", tooltip=tooltip, populate=True
            )

            def refresh_names(_button):
                # Rebind the items, as their extension depends on this
                pos = save_filename.get_selected()
                patterns.splice(0, len(SAVE_PATTERNS), SAVE_PATTERNS)
                save_filename.set_selected(pos)

            re_encode.connect("toggled", refresh_names)
            hbox.append(re_encode)
            return hbox

        vbox.append(create_save_box())
        frame.set_child(vbox)

        self.button = self.add_icon_button(
            _("_Save"), Icons.DOCUMENT_SAVE, Gtk.ResponseType.APPLY
        )
        self.button.set_sensitive(False)
        self.button.connect("clicked", self.__save)
        return frame

    def _update_save_button(self, *_args) -> None:
        children = self.flow_box.get_selected_children()
        # There's nothing to save until the image has loaded
        can_save = bool(children) and self._image_from_child(children[0]).loaded
        self.button.set_sensitive(can_save)

    def __save(self, button):
        child = self.flow_box.get_selected_children()[0]
        data = self.model.get_item(child.get_index())
        img = self._image_from_child(child)
        self._save_images(data, img)

    def _save_images(self, data: CoverData, img: ResizeWebImage):
        paths = self._filenames(self.config.save_pattern, img.extension, full_path=True)
        try:
            first_path = paths.pop()
        except IndexError:
            print_w("No paths to save somewhow", self)
        print_d(f"Saving {data} to {first_path}")
        img.save_image(first_path)
        # Copying faster than potentially resizing
        if paths:
            for path in paths:
                shutil.copy(first_path, path)
            print_d(f"Finished copying to {paths}")
