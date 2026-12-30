# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests a playlist of three songs, where the middle one's file goes missing"""

import shutil
from collections.abc import Generator
from pathlib import Path
from xml.etree.ElementTree import ElementTree

import pytest

from quodlibet import config
from quodlibet.formats import AudioFile
from quodlibet.library import SongFileLibrary
from quodlibet.library.playlist import PlaylistLibrary
from quodlibet.qltk import delete
from quodlibet.util.collection import XSPF_NS, Playlist, XSPFBackedPlaylist
from tests import get_data_path


@pytest.fixture
def library() -> Generator[SongFileLibrary, None, None]:
    config.init()
    library = SongFileLibrary()
    yield library
    library.destroy()
    config.quit()


@pytest.fixture
def playlist(library, tmp_path) -> XSPFBackedPlaylist:
    songs = [
        add_song(library, tmp_path / f"{name}.flac")
        for name in ("first", "middle", "last")
    ]
    pl_dir = tmp_path / "playlists"
    pl_dir.mkdir()
    return PlaylistLibrary(library, str(pl_dir)).create_from_songs(songs, title="test")


@pytest.fixture
def middle(playlist) -> Path:
    return Path(playlist[1].key)


def test_missing_song_keeps_its_place(library, playlist, middle):
    lose_file(library, middle)
    assert names(playlist) == ["first", "(middle)", "last"]
    assert playlist.pl_lib.missing_paths == {str(middle)}
    assert names(reload(playlist)) == ["first", "(middle)", "last"]


def test_returning_song_gets_its_place_back(library, playlist, middle):
    lose_file(library, middle)
    returned = add_song(library, middle)
    assert names(playlist) == ["first", "middle", "last"]
    assert playlist[1] is returned, "Playlist has an outdated copy of the song"


def test_song_moved_to_missing_path_gets_its_place(library, playlist, middle):
    lose_file(library, middle)
    other = add_song(library, middle.with_name("other.flac"))
    library.rename(other, str(middle))
    assert names(playlist) == ["first", "middle", "last"]


def test_missing_song_keeps_its_details(library, playlist, middle):
    original = saved_details(playlist)
    assert original["title"] == "middle"
    lose_file(library, middle)
    assert saved_details(playlist) == original, "Lost when the file went missing"

    reloaded = reload(playlist)
    reloaded.append(reloaded[0])
    reloaded.write()
    assert saved_details(playlist) == original, "Lost when saving after a restart"


def test_user_can_remove_missing_song(playlist, middle):
    middle.unlink()
    playlist.remove_songs([playlist[1]])
    assert names(playlist) == ["first", "last"]


@pytest.mark.parametrize("noticed_first", [False, True])
def test_deleted_song_leaves_playlists(library, playlist, middle, noticed_first):
    song = playlist[1]
    if noticed_first:
        lose_file(library, middle)
    playlist.pl_lib.remove_songs([song])
    assert names(playlist) == ["first", "last"]
    assert names(reload(playlist)) == ["first", "last"]


def test_deleting_file_removes_song_from_playlists(
    library, playlist, middle, monkeypatch
):
    library.playlists = playlist.pl_lib
    dialog = delete.DeleteDialog
    monkeypatch.setattr(dialog, "run", lambda _self: dialog.RESPONSE_DELETE)
    monkeypatch.setattr(delete, "_check_for_playing_song", lambda _songs: None)
    delete._do_delete_songs(None, [playlist[1]], library)
    assert not middle.exists()
    assert names(playlist) == ["first", "last"]


def test_returning_songs_are_signalled_once(library, playlist):
    pl_lib = playlist.pl_lib
    other = pl_lib.create_from_songs(playlist.songs, title="other")
    paths = [Path(song.key) for song in playlist]
    for path in paths:
        path.unlink()
    library.remove(playlist.songs)
    for path in paths:
        shutil.copy(get_data_path("silence-44-s.flac"), path)
    changes = []
    library.connect("changed", lambda _library, songs: changes.append(len(songs)))

    library.add([library.add_filename(str(path), add=False) for path in paths])
    assert names(playlist) == names(other) == ["first", "middle", "last"]
    assert changes == [3]


def test_song_removed_from_library_leaves_playlist(library, playlist):
    library.remove([playlist[1]])
    assert names(playlist) == ["first", "last"]


def add_song(library: SongFileLibrary, path: Path) -> AudioFile:
    shutil.copy(get_data_path("silence-44-s.flac"), path)
    song = library.add_filename(str(path), add=False)
    song["title"] = path.stem
    library.add([song])
    return song


def lose_file(library: SongFileLibrary, path: Path) -> None:
    path.unlink()
    list(library.rebuild([]))


def names(playlist: Playlist) -> list[str]:
    """The names in a playlist, with missing songs in brackets"""
    return [
        f"({Path(song).stem})" if isinstance(song, str) else Path(song.key).stem
        for song in playlist
    ]


def reload(playlist: XSPFBackedPlaylist) -> XSPFBackedPlaylist:
    """The saved playlist, as if Quod Libet had restarted"""
    return PlaylistLibrary(playlist.songs_lib, playlist.dir)[playlist.name]


def saved_details(playlist: XSPFBackedPlaylist) -> dict[str, str | None]:
    """The middle song's details in the XSPF file"""
    root = ElementTree().parse(playlist.path)
    track = root.findall(".//track", namespaces={"": XSPF_NS})[1]
    return {el.tag.rpartition("}")[2]: el.text for el in track}
