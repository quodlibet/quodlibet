Cover Art
=========

Quod Libet can show cover art from three kinds of places:

=================  ==============================================  ==========================
Kind               Where it is kept                                Seen by other players?
=================  ==============================================  ==========================
**Image file**     Next to the songs, e.g. ``cover.jpg``           Usually
**Embedded**       Inside each audio file, as part of its tags     Usually
**Downloaded**     Quod Libet's cache, e.g.                        No
                   ``~/.cache/quodlibet/covers`` on Linux
=================  ==============================================  ==========================

They are separate: adding or removing one kind doesn't change the others.


Which cover is shown?
---------------------

The first one found, in this order:

1. The song's ``artwork_url`` tag, if the *Artwork URL Cover Source* plugin is enabled
2. An image file
3. An embedded image
4. Covers from the other cover source plugins that are enabled:
   Discogs, then MusicBrainz, then Last.fm

*Prefer embedded art*, in the preferences, swaps 2 and 3.


Image files
-----------

Images can be JPEG, PNG or GIF files (``.jpg``, ``.jpeg``, ``.png`` or ``.gif``),
in the same folder as the songs,
or in a sub-folder called ``covers``, ``artwork``, ``images``, ``scan`` or ``scans``.

Quod Libet picks the best match by name. Upper and lower case are the same. It looks for:

* ``cover``, ``folder`` or ``front``, e.g. ``cover.jpg``
* The artist or album, e.g. ``<artist> - <album>.jpg``
* The ``labelid`` tag, e.g. ``COCX-32760.jpg``.
  This beats the others, so it's useful for several albums in one folder.

Other names, such as ``image.jpg``, are ignored.

To choose the names yourself, turn on *Restrict image filename(s)* in the preferences.
Quod Libet then only uses files with those names, in the same folder as the songs.
Embedded and downloaded covers are still used if there's no such file.


Embedded images
---------------

To change these, enable the *Edit Embedded Images* plugin,
then right-click some songs and choose it from the *Plugins* menu:

* *Embed Detected Cover Art* copies the cover Quod Libet currently shows into the songs' files,
  wherever it came from
* *Choose Image…* embeds an image you pick
* *Remove all Images* only removes embedded images, so the songs may still show another cover


Downloading covers
------------------

There are two ways, and they save to different places:

* **To keep them with your music**, use the *Download Cover Art* or *Download Album Art* plugin.
  You choose a cover, and it's saved as an image file next to the songs.
* **Automatically**, by enabling the cover source plugins.
  When Quod Libet shows a song that has no cover, e.g. as it starts playing,
  it downloads one to its cache.
  Your music folders aren't changed.


Finding songs without covers
----------------------------

* ``~picture = ''`` finds songs and albums with no *embedded* image
* ``~picture = y`` finds those that have one

There is no search yet for image files or downloaded covers,
so ``~picture = ''`` also finds albums that have a ``cover.jpg``.


Thumbnails
----------

Small versions of covers are kept in the thumbnail folder shared with other programs
(``~/.cache/thumbnails`` on Linux).
These can be deleted safely, and are created again when needed.
