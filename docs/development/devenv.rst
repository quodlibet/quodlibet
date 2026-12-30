.. include:: ../icons.rst

.. _DevEnv:

Creating a Development Environment
==================================

This will show you how to get the latest and freshest Quod Libet running on
your machine and allow you to change it as you wish. The main task here is to
install all the software which Quod Libet uses and depends on.


Nix Flake
---------

The `Nix Flake <https://wiki.nixos.org/wiki/Flakes>`__ provides Python, Poetry,
GTK, GStreamer and the linters, so nothing else needs installing.
It supports Linux (x86-64) and macOS (Apple Silicon).

With Nix installed and Flakes enabled, run this from the cloned repository::

    $ nix develop
    $ poetry env use python3.12  # Poetry would otherwise use its own Python
    $ poetry install -E plugins
    $ poetry run ./quodlibet.py --debug

Always run Quod Libet and its tests inside ``nix develop``,
or they can crash or hang by mixing in your system's libraries.
For a single command, use ``nix develop -c -- poetry run pytest tests/``.

After ``flake.lock`` changes, old builds can cause GLIBC errors, missing audio
or a hang at startup.
Delete them, then repeat the steps above::

    $ poetry env remove --all
    $ rm -rf "$(poetry config cache-dir)/artifacts"


Poetry
------

Across all environments, we now support Virtualenvs with Pip dependencies,
managed by `Poetry <https://python-poetry.org/>`__.
We currently require Poetry 2.

Installation, once cloned is just::

    $ poetry install


If you want all the *optional* dependencies for various plugins::

    $ poetry install -E plugins


|linux-logo| Linux
------------------

Install GTK, GStreamer and the headers needed to build their Python bindings.
For example, on Ubuntu 24.04 or later::

    $ sudo apt install build-essential git pipx pkg-config python3-dev \
        gir1.2-gst-plugins-base-1.0 gir1.2-gtk-3.0 gir1.2-soup-3.0 \
        gstreamer1.0-plugins-good libcairo2-dev libgirepository-2.0-dev
    $ pipx install poetry

For other distributions, see the list of :ref:`dependencies <Dependencies>`.

Now clone the Git repository and start Quod Libet::

    $ git clone https://github.com/quodlibet/quodlibet.git
    $ cd quodlibet
    $ poetry install
    $ poetry run ./quodlibet.py --debug

To test a branch, run ``git switch BRANCH`` before ``poetry install``.


|macosx-logo| MacOS
-------------------

Install the native dependencies via Homebrew, then use Poetry for Python packages::

    $ brew install cairo dbus gst-libav gst-plugins-bad gst-plugins-good gst-plugins-ugly \
        gstreamer gtk-mac-integration gtk+3 libsoup pkg-config pygobject3
    $ poetry install
    $ poetry run pip install pyobjc

.. |quodlibet.modules ref| replace:: ``quodlibet.modules`` moduleset file
.. _quodlibet.modules ref: https://github.com/quodlibet/quodlibet/tree/main/dev-utils/osx_bundle/modulesets/quodlibet.modules

The brew list above may be out of date; check the ``quodlibet`` metamodule section of the
|quodlibet.modules ref|_ for the authoritative list.

Running the app
~~~~~~~~~~~~~~~

To run Quod Libet from source on macOS, use the helper script in ``dev-utils/macos/``::

    $ ./dev-utils/macos/run.sh

This is required for ``MPRemoteCommandCenter`` and media key routing to work. Without it,
macOS will not route media keys to the process because it lacks a bundle identity.
See ``dev-utils/macos/run.sh`` for details.

Running tests
~~~~~~~~~~~~~

The test suite does not need a bundle identity — run it directly with Poetry::

    $ poetry run pytest tests/

If you want to build a bundle yourself or change/add dependencies,
see the `osx_bundle directory
<https://github.com/quodlibet/quodlibet/tree/main/dev-utils/osx_bundle>`__
in the Git repo for further instructions.


|windows-logo| Windows
----------------------

On Windows we use the `msys2 <http://www.msys2.org/>`__ environment for
development.

Check out the `win_installer
<https://github.com/quodlibet/quodlibet/tree/main/dev-utils/win_installer>`__
directory in the Git repo for further instructions.
