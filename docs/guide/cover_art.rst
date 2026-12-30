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

These can be JPEG, PNG or GIF files, in the same folder as the songs
or in a sub-folder called ``covers``, ``artwork``, ``images``, ``scan`` or ``scans``.

Quod Libet picks the best match by name:

* ``cover``, ``folder`` or ``front``, e.g. ``cover.jpg``
* The artist or album, e.g. ``<artist> - <album>.jpg``
* The ``labelid`` tag, e.g. ``COCX-32760.jpg``, which is useful for several albums in one folder

To use other names, turn on *Restrict image filename(s)* in the preferences.


Adding covers
-------------

These plugins can help:

* *Download Cover Art* and *Download Album Art* let you choose a cover,
  and save it as an image file next to the songs.
* *Edit Embedded Images* adds or removes the images inside songs.
* The *Cover Source* plugins, e.g. *MusicBrainz Cover Source*,
  automatically download missing covers to the cache as you play songs.


Finding songs without covers
----------------------------

Search for ``~picture = ''`` to find songs and albums with no *embedded* image.
This includes any that have an image file, as there is no search for those yet.
