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


class TPlaylistMissingSongs(TestCase):
    """A playlist of three songs, where the middle one's file goes missing"""

    def setUp(self):
        self.dir = Path(mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.library = SongFileLibrary()
        songs = [self._add_song(name) for name in ("first", "middle", "last")]
        self.middle = songs[1]
        self.path = Path(self.middle.key)

        pl_dir = self.dir / "playlists"
        pl_dir.mkdir()
        self.playlists = PlaylistLibrary(self.library, str(pl_dir))
        self.pl = self.playlists.create_from_songs(songs, title="test")

    def test_missing_song_keeps_its_place(self):
        self._lose_file()
        assert self._contents(self.pl) == ["first", "(middle)", "last"]
        assert self._contents(self._reloaded()) == ["first", "(middle)", "last"]

    def test_returning_song_gets_its_place_back(self):
        self._lose_file()
        returned = self._add_song("middle")
        assert self._contents(self.pl) == ["first", "middle", "last"]
        assert self.pl[1] is returned, "Playlist has an outdated copy of the song"

    def test_song_moved_to_missing_path_gets_its_place(self):
        self._lose_file()
        other = self._add_song("other")
        self.library.rename(other, str(self.path))
        assert self._contents(self.pl) == ["first", "middle", "last"]

    def test_missing_song_keeps_its_details(self):
        original = self._saved_details()
        assert original["title"] == "middle"
        self._lose_file()
        assert self._saved_details() == original, "Lost when the file went missing"

        reloaded = self._reloaded()
        reloaded.append(reloaded[0])
        reloaded.write()
        assert self._saved_details() == original, "Lost when saving after a restart"

    def test_user_can_remove_missing_song(self):
        self.path.unlink()
        self.pl.remove_songs([self.middle])
        assert self._contents(self.pl) == ["first", "last"]

    def test_song_removed_from_library_leaves_playlist(self):
        self.library.remove([self.middle])
        assert self._contents(self.pl) == ["first", "last"]

    def _add_song(self, name: str) -> AudioFile:
        path = self.dir / f"{name}.flac"
        shutil.copy(get_data_path("silence-44-s.flac"), path)
        song = self.library.add_filename(str(path), add=False)
        song["title"] = name
        self.library.add([song])
        return song

    def _lose_file(self) -> None:
        self.path.unlink()
        list(self.library.rebuild([]))

    def _contents(self, playlist: Playlist) -> list[str]:
        """The names in a playlist, with missing songs in brackets"""
        return [
            f"({Path(s).stem})" if isinstance(s, str) else Path(s.key).stem
            for s in playlist
        ]

    def _reloaded(self) -> Playlist:
        """The saved playlist, as if Quod Libet had restarted"""
        return PlaylistLibrary(self.library, self.playlists.pl_dir)["test"]

    def _saved_details(self) -> dict[str, str | None]:
        """The middle song's details in the XSPF file"""
        root = ElementTree().parse(self.pl.path)
        track = root.findall(".//track", namespaces={"": XSPF_NS})[1]
        return {el.tag.rpartition("}")[2]: el.text for el in track}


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
