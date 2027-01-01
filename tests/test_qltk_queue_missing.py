# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests a queue of four songs, where the middle two are on a removable drive"""

from collections.abc import Generator
from pathlib import Path

import pytest

from quodlibet import config
from quodlibet.formats import AudioFile
from quodlibet.library import SongFileLibrary
from quodlibet.library.librarians import SongLibrarian
from quodlibet.player.nullbe import NullPlayer
from quodlibet.qltk.queue import QUEUE, PlayQueue, QueueExpander

DRIVE = "/drive"
NAMES = ["first", "usb1", "usb2", "last"]


class Drive:
    """Stands in for the mounted state of `DRIVE`"""

    mounted = True

    def ismount(self, path) -> bool:
        return self.mounted or path != DRIVE


@pytest.fixture
def drive(monkeypatch) -> Drive:
    drive = Drive()
    monkeypatch.setattr("quodlibet.formats._audio.ismount", drive.ismount)
    monkeypatch.setattr("quodlibet.library.file.ismount", drive.ismount)
    return drive


@pytest.fixture
def library(drive) -> Generator[SongFileLibrary, None, None]:
    config.init()
    Path(QUEUE).unlink(missing_ok=True)
    library = new_library()
    library.add([song(name) for name in [*NAMES, "other"]])
    yield library
    library.destroy()
    Path(QUEUE).unlink(missing_ok=True)
    config.quit()


@pytest.fixture
def queue(library) -> Generator[PlayQueue, None, None]:
    queue = PlayQueue(library, NullPlayer())
    enqueue(queue, library, *NAMES)
    yield queue
    queue.destroy()


def test_queue_survives_starting_without_drive(library, queue, drive):
    queue.destroy()
    drive.mounted = False
    library = restart(library)
    for _ in range(2):
        queue = PlayQueue(library, NullPlayer())
        assert names(queue) == ["first", "last"]
        queue.destroy()

    drive.mounted = True
    queue = PlayQueue(restart(library), NullPlayer())
    assert names(queue) == NAMES


def test_songs_return_when_drive_is_mounted(library, queue, drive):
    queue.destroy()
    drive.mounted = False
    library = restart(library)
    queue = PlayQueue(library, NullPlayer())
    drive.mounted = True
    library.unmask(DRIVE)
    assert names(queue) == NAMES


def test_songs_return_after_drive_is_unplugged(library, queue, drive):
    unplug(library, drive)
    assert names(queue) == ["first", "last"]
    plug_in(library, drive)
    assert names(queue) == NAMES


def test_places_follow_queue_changes(library, queue, drive):
    unplug(library, drive)
    del queue.model[0]
    enqueue(queue, library, "other")
    queue.model.insert(0, [library[filename("first")]])
    plug_in(library, drive)
    assert names(queue) == ["usb1", "usb2", "first", "last", "other"]


def test_repeated_song_returns_to_each_place(library, queue, drive):
    enqueue(queue, library, "usb1", "other", "usb1")
    unplug(library, drive)
    plug_in(library, drive)
    assert names(queue) == [*NAMES, "usb1", "other", "usb1"]


def test_songs_returning_in_parts_keep_order(library, queue, drive):
    songs = [library[filename(name)] for name in ("usb2", "usb1")]
    unplug(library, drive)
    for returned in songs:
        library.add([returned])
    assert names(queue) == NAMES


def test_clearing_queue_forgets_missing_songs(library, drive):
    expander = QueueExpander(library, NullPlayer())
    enqueue(expander.queue, library, *NAMES)
    unplug(library, drive)
    expander.queue.clear()
    plug_in(library, drive)
    assert names(expander.queue) == []
    expander.queue.destroy()


def test_song_removed_by_user_does_not_return(library, queue):
    removed = library[filename("usb1")]
    library.remove([removed])
    library.add([removed])
    assert names(queue) == ["first", "usb2", "last"]


def new_library() -> SongFileLibrary:
    library = SongFileLibrary()
    library.librarian = SongLibrarian()
    library.librarian.register(library, "main")
    return library


def filename(name: str) -> str:
    return str(Path(DRIVE if name.startswith("usb") else "/home") / f"{name}.ogg")


def song(name: str) -> AudioFile:
    mountpoint = DRIVE if name.startswith("usb") else "/"
    return AudioFile({"~filename": filename(name), "~mountpoint": mountpoint})


def enqueue(queue: PlayQueue, library: SongFileLibrary, *names: str) -> None:
    for name in names:
        queue.model.append([library[filename(name)]])


def names(queue: PlayQueue) -> list[str]:
    return [Path(song("~filename")).stem for song in queue.model.get()]


def unplug(library: SongFileLibrary, drive: Drive) -> None:
    drive.mounted = False
    library.mask(DRIVE)


def plug_in(library: SongFileLibrary, drive: Drive) -> None:
    drive.mounted = True
    library.unmask(DRIVE)


def restart(library: SongFileLibrary) -> SongFileLibrary:
    """A library loading the same songs, as if Quod Libet had restarted"""
    restarted = new_library()
    restarted._load_init(library.get_content())
    return restarted
