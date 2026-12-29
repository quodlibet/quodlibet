# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
import os
import shutil
from pathlib import Path
from xml.etree.ElementTree import ElementTree

from quodlibet import app
from quodlibet.formats import AudioFile
from quodlibet.library import SongFileLibrary
from quodlibet.util import connect_obj
from quodlibet.util.collection import XSPF_NS, Playlist, FileBackedPlaylist
from tests import TestCase, _TEMP_DIR, get_data_path, mkdtemp
from tests.test_library_libraries import FakeSong
from quodlibet.library.playlist import _DEFAULT_PLAYLIST_DIR, PlaylistLibrary


def AFrange(*args):
    songs = [
        AudioFile(
            {"~filename": f"/tmp/{i}.mp3", "artist": "Foo", "title": f"track-{i}"}
        )
        for i in range(*args)
    ]
    # Need a mountpoint, or everything goes wrong...
    for song in songs:
        song.sanitize()
    return songs


PL_NAME = "The Only"


class TPlaylistLibrary(TestCase):
    Fake = FakeSong
    Frange = staticmethod(AFrange)
    UnderlyingLibrary = SongFileLibrary

    def setUp(self):
        self.underlying = self.UnderlyingLibrary()
        # Need this for ~playlists
        app.library = self.underlying
        self.added = []
        self.changed = []
        self.removed = []

        self._sigs = [
            connect_obj(self.underlying, "changed", list.extend, self.changed),
            connect_obj(self.underlying, "removed", list.extend, self.removed),
        ]

        for song in self.underlying:
            song.sanitize()
        # Populate for every test
        self.underlying.add(self.Frange(12))
        pl_dir = Path(_TEMP_DIR) / _DEFAULT_PLAYLIST_DIR
        self.create_playlist_file(pl_dir)
        self.add_ignored_file(pl_dir)

        # Creates the library
        self.library = self.underlying.playlists

    def create_playlist_file(self, pl_dir) -> None:
        # Won't exist, we haven't started the library yet
        temp_path = Path(_TEMP_DIR).absolute()
        parents = {path.absolute() for path in pl_dir.parents}
        assert temp_path in parents or os.environ.get("CI", False), "Dangerous test!"
        shutil.rmtree(pl_dir, ignore_errors=True)
        os.makedirs(pl_dir)
        fn = FileBackedPlaylist.filename_for(PL_NAME)
        # No PL library given - rely on import
        self.pl = pl = FileBackedPlaylist(str(pl_dir), fn, self.underlying, None)
        pl.extend(sorted(self.underlying)[-3:])
        assert len(pl) == 3, "Should have only the three songs just added"
        diff = set(self.underlying) - set(pl)
        assert all(song in self.underlying for song in pl), f"Missing from lib: {diff}"
        pl.finalize()
        pl.write()

    @staticmethod
    def add_ignored_file(pl_dir):
        # See #3639
        with open(pl_dir / ".gitignore", "w") as f:
            f.write(".backup\n")

    def tearDown(self):
        for pl in list(self.library.values()):
            pl.delete()
        for s in self._sigs:
            self.underlying.disconnect(s)
        self.underlying.destroy()
        # Don't destroy self.library, it's a reference which is gone
        app.library = None

    def test_migrate(self):
        pl_path = Path(self.library.pl_dir)
        path = pl_path / f"{PL_NAME}.xspf"
        assert path.exists(), f"New playlist not found - got {os.listdir(pl_path)}"

    def test_old_playlist_removed(self):
        pl_path = Path(self.library.pl_dir)
        fn = FileBackedPlaylist.filename_for(PL_NAME)
        old_path = pl_path / fn
        assert not old_path.exists(), "Didn't remove old playlist"
        assert len(self.library) == 1

    def test_save_with_name(self):
        song = AudioFile({"~filename": "/dev/null", "title": "Hello, World"})
        pl = self.library.create_from_songs([song], title="moondance!")
        assert pl.name == "moondance!"

    def test_backup(self):
        pl_path = Path(self.library.pl_dir)
        fn = FileBackedPlaylist.filename_for(PL_NAME)
        backup = pl_path / ".backup" / fn
        assert backup.exists(), "Didn't backup"
        with open(backup) as f:
            lines = f.readlines()
        assert len(lines) == 3

    def test_dotfiles_ignored(self):
        pl_path = Path(self.library.pl_dir)
        ignore_path = pl_path / ".gitignore"
        assert ignore_path.exists(), "Shouldn't have removed hidden file"
        assert not any("gitignore" in pl.name for pl in self.library)

    def test_get(self):
        pl = self.library.get(PL_NAME)
        assert pl, f"Not found - got {self.library.items()}"
        assert pl.name == PL_NAME
        assert pl.key == PL_NAME
        assert len(pl.songs) == 3

        assert not self.underlying.get("Another")

    def test_keys(self):
        assert list(self.library.keys()) == [PL_NAME]

    def test_has_key(self):
        assert self.library.has_key(PL_NAME)

    def test_misc_collection(self):
        assert self.library.values()

    def test_items(self):
        assert self.library.items() == [(PL_NAME, self.pl)]

    def test_remove_songs(self):
        pl = self.library[PL_NAME]
        all_contents = list(self.underlying.values())
        assert all(song in self.underlying for song in pl), "Not all songs are in lib"
        removed = self.underlying.remove(all_contents)
        assert set(removed) == set(all_contents), "Not everything removed from lib"
        assert not pl.songs, f"PL should have no songs, has: {list(pl)}"

    def _add_real_songs(self) -> list[AudioFile]:
        temp = Path(mkdtemp())
        self.addCleanup(shutil.rmtree, temp)
        songs = []
        for i in range(3):
            path = temp / f"{i}.flac"
            shutil.copy(get_data_path("silence-44-s.flac"), path)
            songs.append(self.underlying.add_filename(str(path)))
        return songs

    def test_song_removed_from_library_leaves_playlist(self):
        songs = self._add_real_songs()
        pl = self.library.create_from_songs(songs)
        self.underlying.remove(songs[1:2])
        assert list(pl) == [songs[0], songs[2]]

    def test_missing_song_keeps_place_and_returns(self):
        songs = self._add_real_songs()
        pl = self.library.create_from_songs(songs, title="temporary")
        path = Path(songs[1]("~filename"))
        hidden = path.rename(path.with_suffix(".hidden"))
        list(self.underlying.rebuild([]))
        assert pl.songs == [songs[0], songs[2]]
        saved = list(self.reload_from_disk()["temporary"])
        assert saved == [songs[0], str(path), songs[2]]

        hidden.rename(path)
        returned = self.underlying.add_filename(str(path))
        assert list(pl) == [songs[0], returned, songs[2]]
        assert list(self.reload_from_disk()["temporary"]) == list(pl)

    def test_missing_song_keeps_details(self):
        songs = self._add_real_songs()
        songs[1].update(title="Gone", artist="Away", musicbrainz_trackid="some-id")
        pl = self.library.create_from_songs(songs, title="temporary")

        def saved_details() -> dict[str, str | None]:
            root = ElementTree().parse(pl.path)
            track = root.findall(".//track", namespaces={"": XSPF_NS})[1]
            return {el.tag.rpartition("}")[2]: el.text for el in track}

        original = saved_details()
        assert original["title"] == "Gone"
        assert original["identifier"].endswith("some-id")

        Path(songs[1]("~filename")).unlink()
        list(self.underlying.rebuild([]))
        assert saved_details() == original

        reloaded = self.reload_from_disk()["temporary"]
        reloaded.append(songs[0])
        reloaded.write()
        assert saved_details() == original

    def test_song_moved_to_missing_path_returns(self):
        songs = self._add_real_songs()
        pl = self.library.create_from_songs(songs)
        path = Path(songs[1]("~filename"))
        elsewhere = path.rename(path.with_name("elsewhere.flac"))
        list(self.underlying.rebuild([]))
        song = self.underlying.add_filename(str(elsewhere))

        elsewhere.rename(path)
        self.underlying.move_song(song, str(path))
        self.underlying.changed([song])
        assert list(pl) == [songs[0], song, songs[2]]

    def test_user_can_remove_missing_song(self):
        songs = self._add_real_songs()
        pl = self.library.create_from_songs(songs)
        Path(songs[1]("~filename")).unlink()
        pl.remove_songs(songs[1:2])
        assert list(pl) == [songs[0], songs[2]]

    def reload_from_disk(self) -> PlaylistLibrary:
        """Loads all playlists afresh, as if Quod Libet had restarted.

        :returns: a new library, unaffected by later changes
        """
        reloaded = PlaylistLibrary(self.underlying, self.library.pl_dir)
        reloaded.destroy()
        return reloaded

    def test_removed_songs_are_saved(self):
        songs = sorted(self.underlying)[:3]
        pl = self.library.create("temporary")
        pl.extend(songs)
        pl.remove_songs(songs[:1])
        assert list(self.reload_from_disk()["temporary"]) == songs[1:]

    def test_removed_duplicates_are_saved(self):
        songs = sorted(self.underlying)[:3]
        pl = self.library.create("temporary")
        pl.extend(songs + songs)
        pl.remove_songs(songs, leave_dupes=True)
        assert list(self.reload_from_disk()["temporary"]) == songs

    def test_reload_renamed_with_trailing_slash(self):
        songs = sorted(self.underlying)[:3]
        pl = self.library.create("temporary")
        pl.extend(songs)
        pl.rename("My Mix/")

        reloaded = self.reload_from_disk()
        assert set(reloaded.keys()) == {PL_NAME, "My Mix/"}
        assert list(reloaded["My Mix/"]) == songs

    def test_misc(self):
        # It shouldn't implement FileLibrary etc
        assert not getattr(self.library, "filename", None)


class TPlaylistLibrarySignals(TestCase):
    def setUp(self):
        self.lib = lib = SongFileLibrary()
        self.received = []

        def listen(name, items):
            self.received.append(name)

        self._sigs = [
            connect_obj(lib, "added", listen, "added"),
            connect_obj(lib, "changed", listen, "changed"),
            connect_obj(lib, "removed", listen, "removed"),
        ]

        self.pl_lib: PlaylistLibrary = lib.playlists
        self._asigs = [
            connect_obj(self.pl_lib, "added", listen, "pl_added"),
            connect_obj(self.pl_lib, "changed", listen, "pl_changed"),
            connect_obj(self.pl_lib, "removed", listen, "pl_removed"),
        ]
        songs = AFrange(3)
        self.lib.add(songs)

    def test_add_remove(self):
        pl = Playlist("only", self.lib, self.pl_lib)
        assert self.received == ["added", "pl_added"]
        self.received.clear()

        # Update playlist, should trigger changes in files too
        pl.extend(self.lib._contents.values())
        # Changing files then does trigger another change,
        # annoying but seems impossible to avoid if we want to save metadata, ~playlists
        assert self.received == ["pl_changed", "changed", "pl_changed"]
        self.received.clear()

        # Remove some songs and watch the playlist change
        songs = list(self.lib._contents.values())
        self.lib.remove(songs[:2])
        assert self.received == ["removed", "pl_changed", "changed", "pl_changed"]
        self.received.clear()

        pl.delete()
        assert self.received == ["pl_removed"]

    def test_songs_changes_have_no_effect(self):
        self.received.clear()
        self.lib.changed(list(self.lib)[0:1])
        assert self.received == ["changed"]

    def test_rename_playlist_emits_changed(self):
        self.received.clear()
        old_name = "New Playlist (1)"
        pl = Playlist(old_name, self.lib, self.pl_lib)
        new_name = "✨ Nice new name!"
        pl.rename(new_name)
        assert pl.name == new_name
        assert pl in self.pl_lib
        assert old_name not in self.pl_lib._contents.keys(), "Old key still there"
        assert self.received == ["pl_added", "pl_changed"]

    def tearDown(self):
        for s in self._asigs:
            self.pl_lib.disconnect(s)
        for s in self._sigs:
            self.lib.disconnect(s)
        self.lib.destroy()
