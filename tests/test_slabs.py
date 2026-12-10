"""Test slab allocation, automove settings, and reassign commands."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestSlabs(unittest.TestCase):
    """Verify slab class allocation stats and runtime slabs automove toggling."""

    server: ClassVar[MemcachedServer]
    mc: MemcachedClient

    @classmethod
    def setUpClass(cls) -> None:
        """Start a memcached server with slab_reassign and slab_automove enabled."""
        cls.server = MemcachedServer(
            extra_args=["-o", "slab_reassign,slab_automove=1"]
        ).start()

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

    def test_slab_reassign(self) -> None:
        """Verify allocating items across slab classes and toggling slabs automove."""
        self.mc.set("small_item", "x" * 64)
        self.mc.set("larger_item", "x" * 512)

        st = self.mc.stats("slabs")
        self.assertIn("active_slabs", st)

        self.mc.send_cmd("slabs automove 0")
        res = self.mc.readline().strip()
        self.assertEqual(res, "OK")

        self.mc.send_cmd("slabs automove 1")
        res = self.mc.readline().strip()
        self.assertEqual(res, "OK")


if __name__ == "__main__":
    unittest.main()
