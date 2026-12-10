"""Test dynamically resizing maximum memory limit."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestDynMaxbytes(unittest.TestCase):
    """Verify runtime cache_memlimit resizing updates stats settings maxbytes."""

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

    def test_resize_maxbytes(self) -> None:
        """Verify cache_memlimit 128 updates maxbytes to 128 MiB."""
        st = self.mc.stats("settings")
        self.assertTrue(int(st["maxbytes"]) > 0)

        self.mc.send_cmd("cache_memlimit 128")
        res = self.mc.readline().strip()
        self.assertEqual(res, "OK")

        st2 = self.mc.stats("settings")
        self.assertEqual(int(st2["maxbytes"]), 128 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
