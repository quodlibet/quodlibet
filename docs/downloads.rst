.. _Downloads:

.. include:: icons.rst

Downloads
=========

================ ================================================ ==========================================
**Linux:**       |flatpak-logo| :ref:`Flatpak <flatpak>`
   \             |ubuntu-logo| :ref:`Ubuntu <ubuntu>`             |debian-logo| :ref:`Debian <debian>`
   \             |fedora-logo| :ref:`Fedora <fedora>`             |opensuse-logo| :ref:`openSUSE <opensuse>`
   \             |arch-logo| :ref:`Arch Linux <arch>`
**Windows:**     |windows-logo| :ref:`Windows <windows>`
**macOS:**       |macosx-logo| :ref:`macOS <macosx>`
**Development:** |source-logo| :ref:`Release Tarballs <tarballs>`
================ ================================================ ==========================================

All files are signed with the following key: `0EBF 782C 5D53 F7E5 FB02  A667 46BD 761F 7A49 B0EC <http://keyserver.ubuntu.com/pks/lookup?op=vindex&search=0x46BD761F7A49B0EC&fingerprint=on>`__

----


.. _tarballs:

|source-logo| Release Tarballs
------------------------------

.. include:: tables/default.rst

For old releases see the `full file listing <https://github.com/quodlibet/quodlibet/releases>`__.


.. _flatpak:

|flatpak-logo| Flatpak
----------------------

* `Quod Libet <https://flathub.org/apps/details/io.github.quodlibet.QuodLibet>`__ on Flathub
* `Ex Falso <https://flathub.org/apps/details/io.github.quodlibet.ExFalso>`__ on Flathub

.. _ubuntu:

|ubuntu-logo| Ubuntu
--------------------

::

    $ sudo add-apt-repository ppa:lazka/ppa

.. _debian:

|debian-logo| Debian
--------------------

* Debian Stable (Trixie)::

    # deb http://lazka.github.io/ql-debian/stable/ quodlibet-stable/

    curl -fsSL "https://keyserver.ubuntu.com/pks/lookup?op=get&options=mr&search=0x5A62D0CAB6264964" | sudo gpg --dearmor -o /etc/apt/keyrings/key-5A62D0CAB6264964.gpg
    echo -e "Types: deb\nURIs: http://lazka.github.io/ql-debian/stable\nSuites: quodlibet-stable/\nComponents: \nSigned-By: /etc/apt/keyrings/key-5A62D0CAB6264964.gpg" | sudo tee /etc/apt/sources.list.d/quodlibet.sources   
    sudo apt update
    sudo apt install quodlibet

* Debian Bookworm::

    # deb http://lazka.github.io/ql-debian/stable/ quodlibet-stable/

    sudo apt-key adv --keyserver keyserver.ubuntu.com --recv-keys 5A62D0CAB6264964
    sudo apt update
    sudo apt install quodlibet


.. _fedora:

|fedora-logo| Fedora
--------------------

* `Fedora Stable Repo <https://software.opensuse.org/download.html?project=home%3Alazka0%3Aql-stable&package=quodlibet>`__

Check out the `official
repos <https://packages.fedoraproject.org/pkgs/quodlibet/>`__ first -
they usually contain the latest release.


.. _opensuse:

|opensuse-logo| openSUSE
------------------------

* `openSUSE Stable Repo <https://software.opensuse.org/download.html?project=home%3Alazka0%3Aql-stable&package=quodlibet>`__

.. _arch:

|arch-logo| Arch Linux
----------------------

::

    $ pacman -S quodlibet


.. _windows:

|windows-logo| Windows
----------------------

.. include:: tables/windows.rst

.. include:: tables/windows_portable.rst

For old releases see the `full file listing <https://github.com/quodlibet/quodlibet/releases>`__.


.. _macosx:

|macosx-logo| macOS
-------------------

.. include:: tables/osx_quodlibet.rst

.. include:: tables/osx_exfalso.rst

For old releases see the `full file listing <https://github.com/quodlibet/quodlibet/releases>`__.


Updating
--------

Quod Libet does not check for updates itself.
How you update depends on how you installed it:

* If you installed it from your distribution, Flatpak or another package
  repository, update it the same way as your other packages.
  Your settings and library are kept.
* On Windows and macOS, download the new version from this page and
  install it over the existing installation.
  Your settings and library are kept, as they are stored separately
  from the application.
* The Windows portable version keeps its settings in its own folder,
  so extract the new version to a new folder and copy your settings
  over, or check the release notes for what to keep.

Before updating, check the
`release notes <https://github.com/quodlibet/quodlibet/releases>`__
for any breaking changes or steps that need to be done by hand.
