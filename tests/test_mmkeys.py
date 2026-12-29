# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from unittest.mock import patch

import pytest

from tests import TestCase, init_fake_app, destroy_fake_app

from quodlibet import app
from quodlibet.mmkeys import MMKeysHandler, iter_backends
from quodlibet.mmkeys._base import MMKeysImportError


class TMmKeys(TestCase):
    def setUp(self):
        init_fake_app()

    def tearDown(self):
        destroy_fake_app()

    def test_handler(self):
        handler = MMKeysHandler(app)
        handler.quit()

    def test_keybinder_is_inactive_on_wayland(self):
        try:
            from quodlibet.mmkeys import keybinder
        except MMKeysImportError:
            pytest.skip("Keybinder not available")
        with patch.object(keybinder, "is_wayland", return_value=True):
            assert not keybinder.KeybinderBackend.is_active()

    def test_backends(self):
        for backend in iter_backends():
            if not backend.is_active():
                continue
            instance = backend("Foo", lambda action: None)
            instance.grab()
            instance.cancel()
            instance.cancel()
