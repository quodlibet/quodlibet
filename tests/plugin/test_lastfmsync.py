# Copyright 2026 Som Samantray
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import sqlite3
import threading
from unittest.mock import patch

from gi.repository import Gtk

from quodlibet import config
from tests.plugin import PluginTestCase


class _ThreadBoundShelf:
    """In-memory shelf enforcing single-thread affinity like Python 3.13 dbm.sqlite3."""

    def __init__(self, backing: dict):
        self._backing = backing
        self._thread_id = threading.get_ident()
        self.closed = False

    def _check_thread(self):
        if threading.get_ident() != self._thread_id:
            raise sqlite3.ProgrammingError(
                "SQLite objects created in a thread can only be used in that "
                "same thread."
            )

    def __enter__(self):
        self._check_thread()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def setdefault(self, key, default):
        self._check_thread()
        return self._backing.setdefault(key, default)

    def __setitem__(self, key, value):
        self._check_thread()
        self._backing[key] = value

    def __getitem__(self, key):
        self._check_thread()
        return self._backing[key]

    def close(self):
        self._check_thread()
        self.closed = True


class TLastFMSync(PluginTestCase):
    def setUp(self):
        config.init()
        self.mod = self.modules["Last.fm Sync"]
        self.plugin = self.plugins["Last.fm Sync"].cls()

    def tearDown(self):
        config.quit()

    def test_cache_shelf_is_not_shared_across_threads(self):
        """Regression test for #4807: runner() must open its own shelf on its thread."""
        backing: dict = {}
        opened: list[_ThreadBoundShelf] = []
        worker_threads: list[threading.Thread] = []
        worker_errors: list[BaseException] = []
        real_thread = self.mod.Thread

        def open_shelf(*_args, **_kwargs):
            shelf = _ThreadBoundShelf(backing)
            opened.append(shelf)
            return shelf

        def tracked_thread(*args, **kwargs):
            target = kwargs.get("target")
            target_args = kwargs.get("args", ())

            def wrapped(*a, **kw):
                try:
                    target(*a, **kw)
                except BaseException as exc:
                    worker_errors.append(exc)

            t = real_thread(target=wrapped, args=target_args)
            worker_threads.append(t)
            return t

        class _FakeDialog:
            def __init__(self, _parent):
                pass

            def progress(self, _msg, _frac):
                pass

            def run(self):
                for t in worker_threads:
                    t.join(timeout=5)
                return Gtk.ResponseType.REJECT

            def destroy(self):
                pass

        def fake_update_charts(cache_self, _progress=None):
            cache_self.registered = 123456
            return True

        config.set("plugins", "lastfmsync_username", "testuser")
        with (
            patch.object(self.mod.shelve, "open", side_effect=open_shelf),
            patch.object(self.mod, "LastFMSyncWindow", _FakeDialog),
            patch.object(self.mod, "Thread", side_effect=tracked_thread),
            patch.object(self.mod.LastFMSyncCache, "update_charts", fake_update_charts),
        ):
            self.plugin.plugin_songs([])

        assert worker_errors == []
        assert len(opened) == 2
        assert all(shelf.closed for shelf in opened)
        assert backing["testuser"].registered == 123456
