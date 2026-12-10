"""Test server error handling for malformed and bogus commands."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestBogusCommands(unittest.TestCase):
    """Verify memcached rejects unknown verbs and malformed command arguments cleanly."""

    server: ClassVar[MemcachedServer]
    mc: MemcachedClient

    @classmethod
    def setUpClass(cls) -> None:
        """Start a shared memcached server instance."""
        cls.server = MemcachedServer().start()

    @classmethod
    def tearDownClass(cls) -> None:
        """Stop the shared memcached server instance."""
        cls.server.stop()

    def setUp(self) -> None:
        """Open a fresh client connection before each test."""
        self.mc = self.server.client()

    def tearDown(self) -> None:
        """Close the client connection after each test."""
        self.mc.close()

    def test_unknown_command(self) -> None:
        """Verify an unknown verb yields ERROR."""
        self.mc.send_cmd("boguscommand")
        res = self.mc.readline().strip()
        self.assertEqual(res, "ERROR")

    def test_malformed_set(self) -> None:
        """Verify an incomplete set command returns CLIENT_ERROR or ERROR."""
        self.mc.send_cmd("set foo 0")
        res = self.mc.readline().strip()
        self.assertTrue(res.startswith(("CLIENT_ERROR", "ERROR")))

    def test_non_numeric_flags(self) -> None:
        """Verify non-numeric flags in set return an error response."""
        self.mc.send_cmd("set foo notanumber 0 5\r\nhello")
        res = self.mc.readline().strip()
        self.assertIn("ERROR", res)

    def test_negative_bytes(self) -> None:
        """Verify negative byte length in set returns an error response."""
        self.mc.send_cmd("set foo 0 0 -1\r\nhello")
        res = self.mc.readline().strip()
        self.assertIn("ERROR", res)


if __name__ == "__main__":
    unittest.main()
