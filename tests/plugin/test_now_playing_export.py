# Copyright 2026 ferrum.dev
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

import json
import os
import shutil
import tempfile
from unittest import mock

from quodlibet import app, config
from quodlibet.formats import AudioFile
from tests import init_fake_app, destroy_fake_app
from tests.plugin import PluginTestCase

SONG = AudioFile(
    {
        "~filename": os.path.join(os.sep, "music", "song.ogg"),
        "title": "Some Title",
        "album": "Some Album",
        "artist": "Artist One\nArtist Two",
        "~#length": 200,
    }
)


class TNowPlayingExport(PluginTestCase):
    def setUp(self):
        config.init()
        init_fake_app()
        self.mod = self.modules["now_playing_export"]
        self.temp_dir = tempfile.mkdtemp()
        self.path = os.path.join(self.temp_dir, "now_playing.json")
        self.plugin = self.mod.NowPlayingExport()
        self.plugin.config_set("path", self.path)
        self.plugin.enabled()

    def tearDown(self):
        self.plugin.disabled()
        app.player.song = None
        shutil.rmtree(self.temp_dir)
        destroy_fake_app()
        config.quit()
        del self.mod

    def _read(self):
        with open(self.path, encoding="utf-8") as f:
            return f.read()

    def _read_json(self):
        return json.loads(self._read())

    def _play(self, song=SONG):
        app.player.song = song
        app.player.paused = False
        self.plugin.plugin_on_song_started(song)

    def test_default_path(self):
        self.plugin.config_set("path", "")
        self.assertEqual(self.plugin.get_path(), self.mod.default_path())
        self.assertEqual(os.path.basename(self.mod.default_path()), "now_playing.json")

    def test_song_started(self):
        self._play()
        info = self._read_json()
        self.assertEqual(info["state"], "playing")
        self.assertEqual(info["title"], "Some Title")
        self.assertEqual(info["album"], "Some Album")
        self.assertEqual(info["artist"], "Artist One, Artist Two")
        self.assertEqual(info["position"], 0)
        self.assertEqual(info["duration"], 200)
        self.assertTrue(info["timestamp"] > 0)

    def test_stopped(self):
        self._play()
        self.plugin.plugin_on_song_started(None)
        info = self._read_json()
        self.assertEqual(info["state"], "stopped")
        self.assertEqual(info["title"], "")

    def test_skip_to_next_song_is_not_stop(self):
        # Skipping emits song-ended(stopped=True), then song-started(next)
        self._play()
        other = AudioFile(dict(SONG, title="Next Title"))
        self.plugin.plugin_on_song_ended(SONG, True)
        self.assertEqual(self._read_json()["state"], "playing")
        self._play(other)
        info = self._read_json()
        self.assertEqual(info["state"], "playing")
        self.assertEqual(info["title"], "Next Title")

    def test_pause_unpause(self):
        self._play()
        app.player.paused = True
        self.plugin.plugin_on_paused()
        info = self._read_json()
        self.assertEqual(info["state"], "paused")
        self.assertEqual(info["title"], "Some Title")
        app.player.paused = False
        self.plugin.plugin_on_unpaused()
        self.assertEqual(self._read_json()["state"], "playing")

    def test_seek(self):
        self._play()
        self.plugin.plugin_on_seek(SONG, 61500)
        self.assertEqual(self._read_json()["position"], 61.5)

    def test_enabled_disabled(self):
        self.plugin.disabled()
        app.player.song = SONG
        app.player.paused = True
        self.plugin.enabled()
        info = self._read_json()
        self.assertEqual(info["state"], "paused")
        self.assertIs(info["enabled"], True)
        self.plugin.disabled()
        info = self._read_json()
        self.assertEqual(info["state"], "stopped")
        self.assertIs(info["enabled"], False)

    def _check_stopped_with(self, **attrs):
        """Runs _check_stopped() against a stub player state."""

        class StubPlayer:
            def get_position(self):
                return attrs.get("position", 0)

        player = StubPlayer()
        player.__dict__.update(attrs)
        stub_app = type("StubApp", (), {"player": player})
        with mock.patch.object(self.mod, "app", stub_app):
            return self.plugin._check_stopped()

    def test_stop_detected(self):
        # Stop = pause + seek to 0 + pipeline teardown (not seekable)
        self._play()
        result = self._check_stopped_with(
            paused=True, song=SONG, seekable=False, position=0
        )
        self.assertFalse(result)
        self.assertEqual(self._read_json()["state"], "stopped")

    def test_plain_pause_is_not_stop(self):
        self._play()
        self._check_stopped_with(paused=True, song=SONG, seekable=True, position=30000)
        self.assertEqual(self._read_json()["state"], "playing")

    def test_enabled_without_song(self):
        self.plugin.disabled()
        app.player.song = None
        self.plugin.enabled()
        self.assertEqual(self._read_json()["state"], "stopped")

    def test_text_format(self):
        self.plugin.config_set("format", "text")
        self._play()
        self.assertEqual(self._read(), "Some Title - Some Album")
        self.plugin.config_set("pattern", "<artist|<artist>: ><title>")
        self.plugin.plugin_on_seek(SONG, 1000)
        self.assertEqual(self._read(), "Artist One, Artist Two: Some Title")
        self.plugin.plugin_on_song_started(None)
        self.assertEqual(self._read(), "")

    def test_no_temp_files_left(self):
        self._play()
        self.plugin.plugin_on_paused()
        self.assertEqual(os.listdir(self.temp_dir), ["now_playing.json"])

    def test_creates_missing_directory(self):
        path = os.path.join(self.temp_dir, "sub", "out.json")
        self.plugin.config_set("path", path)
        self._play()
        self.assertTrue(os.path.isfile(path))

    def test_path_expands_user(self):
        self.plugin.config_set("path", os.path.join("~", "np.json"))
        self.assertEqual(
            self.plugin.get_path(), os.path.join(os.path.expanduser("~"), "np.json")
        )

    def test_replace_retried_while_file_busy(self):
        real_replace = os.replace
        calls = []

        def flaky_replace(src, dst):
            calls.append(src)
            if len(calls) < 3:
                raise PermissionError("busy")
            real_replace(src, dst)

        with (
            mock.patch.object(self.mod.os, "replace", flaky_replace),
            mock.patch.object(self.mod, "REPLACE_RETRY_DELAY", 0),
        ):
            self._play()
        self.assertEqual(len(calls), 3)
        self.assertEqual(self._read_json()["state"], "playing")

    def test_replace_gives_up_when_file_stays_busy(self):
        def busy_replace(src, dst):
            raise PermissionError("busy")

        with (
            mock.patch.object(self.mod.os, "replace", busy_replace),
            mock.patch.object(self.mod, "REPLACE_RETRY_DELAY", 0),
        ):
            self._play()
        # The old file is kept and no temporary file is left behind
        self.assertEqual(os.listdir(self.temp_dir), ["now_playing.json"])
        self.assertEqual(self._read_json()["state"], "stopped")

    def test_settings_change_rewrites_only_when_enabled(self):
        self._play()
        self.plugin.config_set("format", "text")
        self.plugin._rewrite()
        self.assertEqual(self._read(), "Some Title - Some Album")

        self.plugin.disabled()
        self.assertEqual(self._read(), "")
        self.plugin.config_set("format", "json")
        self.plugin._rewrite()
        self.assertEqual(self._read(), "")

    def test_queued_stop_check_ignored_after_disable(self):
        self._play()
        self.plugin.disabled()
        os.remove(self.path)
        self._check_stopped_with(paused=True, song=SONG, seekable=False, position=0)
        self.assertFalse(os.path.exists(self.path))

    def test_write_error_is_ignored(self):
        # A directory can't be replaced by a file
        os.mkdir(os.path.join(self.temp_dir, "blocked"))
        self.plugin.config_set("path", os.path.join(self.temp_dir, "blocked"))
        self._play()
        self.assertEqual(
            sorted(os.listdir(self.temp_dir)), ["blocked", "now_playing.json"]
        )
