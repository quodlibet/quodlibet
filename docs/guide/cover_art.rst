Cover Art
=========

Quod Libet can show cover art from three kinds of places:

* **Image files** next to your songs, e.g. ``cover.jpg``
* **Embedded images**, stored inside each song's file
* **Downloaded covers**, kept in Quod Libet's cache, so other players won't see them

They are separate: adding or removing one kind doesn't change the others.

Image files are used first, then embedded images, then downloaded covers.
To use embedded images first, turn on *Prefer embedded art* in the preferences.


Image files
-----------

Put these in the same folder as the songs, or in a sub-folder such as ``covers``.

Quod Libet picks the best match by name, e.g. ``cover.jpg``, ``folder.jpg``,
or one containing the artist, album or ``labelid`` tag.
To use other names, turn on *Restrict image filename(s)* in the preferences.


Adding covers
-------------

There are plugins to download covers, or to change the images embedded in songs.
Search for "cover" or "embedded" in the *Plugins* window.

Some save image files next to your songs.
The *Cover Source* ones only download to the cache, as you play songs.


Finding songs without covers
----------------------------

Search for ``~picture = ''`` to find songs and albums with no *embedded* image.
This includes any that have an image file instead.
