"""Test server statistics reporting."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestStats(unittest.TestCase):
    """Verify general stats, stats settings, stats items, and stats slabs outputs."""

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

    def test_general_stats(self) -> None:
        """Verify default stats returns core runtime metrics."""
        st = self.mc.stats()
        self.assertIn("pid", st)
        self.assertIn("uptime", st)
        self.assertIn("time", st)
        self.assertIn("version", st)
        self.assertIn("curr_items", st)
        self.assertIn("total_items", st)
        self.assertIn("bytes", st)
        self.assertIn("curr_connections", st)
        self.assertIn("total_connections", st)
        self.assertIn("cmd_get", st)
        self.assertIn("cmd_set", st)

    def test_settings_stats(self) -> None:
        """Verify stats settings reports server configuration fields."""
        st = self.mc.stats("settings")
        self.assertIn("maxconns", st)
        self.assertIn("tcpport", st)
        self.assertIn("udpport", st)
        self.assertIn("inter", st)
        self.assertIn("verbosity", st)
        self.assertIn("oldest", st)

    def test_items_and_slabs_stats(self) -> None:
        """Verify stats items and stats slabs return dictionaries with active_slabs."""
        self.mc.set("stat_key", "stat_val")
        items_st = self.mc.stats("items")
        self.assertIsInstance(items_st, dict)

        slabs_st = self.mc.stats("slabs")
        self.assertIsInstance(slabs_st, dict)
        self.assertIn("active_slabs", slabs_st)


if __name__ == "__main__":
    unittest.main()
