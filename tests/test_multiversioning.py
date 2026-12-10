"""Test overwriting existing keys repeatedly."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestMultiversioning(unittest.TestCase):
    """Verify repeated overwrites of the same key consistently expose the latest generation."""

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

    def test_overwriting_same_key(self) -> None:
        """Verify 20 consecutive set operations on one key update its value each time."""
        key = "multi_key"
        for i in range(20):
            val = f"value_generation_{i}"
            res = self.mc.set(key, val)
            self.assertEqual(res, "STORED")

            data = self.mc.get(key)
            self.assertEqual(data[key][0], val)


if __name__ == "__main__":
    unittest.main()
