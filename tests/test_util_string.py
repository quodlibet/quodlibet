# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

from tests import TestCase

from quodlibet.util.string import decode_text_file, isascii


class Tisascii(TestCase):
    def test_main(self):
        assert isascii("")
        assert isascii("")
        assert isascii("abc")
        assert isascii("abc")
        assert not isascii("\xffbc")
        assert not isascii("übc")


class Tdecode_text_file(TestCase):
    def test_no_bom(self):
        assert decode_text_file(b"") == ""
        assert decode_text_file("blasé 😬\r\n".encode()) == "blasé 😬\r\n"

    def test_removes_bom(self):
        for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
            assert decode_text_file("\ufeffblasé 😬".encode(encoding)) == "blasé 😬"

    def test_replaces_invalid_data(self):
        assert decode_text_file("é!".encode("latin-1")) == "\ufffd!"
        # Truncated half way through a character
        assert decode_text_file("\ufeffab".encode("utf-16-le")[:-1]) == "a\ufffd"
