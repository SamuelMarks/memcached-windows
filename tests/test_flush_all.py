"""Test cache flushing commands."""

from __future__ import annotations

import os
import sys
import time
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestFlushAll(unittest.TestCase):
    """Verify immediate and delayed flush_all invalidation semantics."""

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

    def test_immediate_flush(self) -> None:
        """Verify flush_all with no delay immediately invalidates cached items."""
        self.mc.set("f1", "val1")
        self.mc.set("f2", "val2")
        self.assertEqual(len(self.mc.get("f1", "f2")), 2)

        self.assertEqual(self.mc.flush_all(), "OK")
        self.assertEqual(len(self.mc.get("f1", "f2")), 0)

    def test_delayed_flush(self) -> None:
        """Verify flush_all with a 2-second delay preserves items until deadline."""
        self.mc.set("df1", "val1")
        self.assertEqual(len(self.mc.get("df1")), 1)

        self.assertEqual(self.mc.flush_all(delay=2), "OK")
        self.assertEqual(len(self.mc.get("df1")), 1)

        time.sleep(2.5)
        self.assertEqual(len(self.mc.get("df1")), 0)


if __name__ == "__main__":
    unittest.main()
