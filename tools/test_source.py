"""Protect against interrupted archive downloads and misaligned publisher range responses."""

import http.client
import io
import unittest
from unittest.mock import patch

from tools.source import read_archive


class Response(io.BytesIO):
    def __init__(self, data, status, headers, short=False):
        super().__init__(data)
        self.status = status
        self.headers = headers
        self.short = short

    def read(self, *args):
        chunk = super().read(*args)
        if self.short:
            raise http.client.IncompleteRead(chunk, 3)
        return chunk


class ArchiveRanges(unittest.TestCase):
    @patch("tools.source.urllib.request.urlopen")
    def test_verified_continuation(self, request):
        request.side_effect = [
            Response(b"abc", 200, {"Content-Length": "6"}, True),
            Response(b"def", 206, {"Content-Range": "bytes 3-5/6"}),
        ]
        self.assertEqual(read_archive("https://example.test/prices.zip", 1), b"abcdef")
        self.assertEqual(
            request.call_args_list[1].args[0].get_header("Range"), "bytes=3-"
        )

    @patch("tools.source.urllib.request.urlopen")
    def test_restarted_server_returns_whole_file(self, request):
        request.side_effect = [
            Response(b"abc", 200, {"Content-Length": "6"}, True),
            Response(b"abcdef", 200, {"Content-Length": "6"}),
        ]
        self.assertEqual(read_archive("https://example.test/prices.zip", 1), b"abcdef")

    @patch("tools.source.urllib.request.urlopen")
    def test_range_offset_must_match(self, request):
        request.side_effect = [
            Response(b"abc", 200, {"Content-Length": "6"}, True),
            Response(b"bcdef", 206, {"Content-Range": "bytes 1-5/6"}),
        ]
        with self.assertRaisesRegex(OSError, "unexpected partial"):
            read_archive("https://example.test/prices.zip", 1)


if __name__ == "__main__":
    unittest.main()
