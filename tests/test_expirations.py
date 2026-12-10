"""Test item TTL expiration behavior."""

from __future__ import annotations

import os
import sys
import time
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestExpirations(unittest.TestCase):
    """Verify finite TTL items expire on schedule and zero-TTL items persist."""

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

    def test_ttl_expiration(self) -> None:
        """Verify an item stored with a 2-second TTL expires after 2.5 seconds."""
        self.assertEqual(self.mc.set("expire_key", "expire_val", exptime=2), "STORED")
        res = self.mc.get("expire_key")
        self.assertIn("expire_key", res)

        time.sleep(2.5)

        res = self.mc.get("expire_key")
        self.assertNotIn("expire_key", res)

    def test_permanent_item(self) -> None:
        """Verify an item stored with exptime=0 remains available."""
        self.assertEqual(self.mc.set("perm_key", "perm_val", exptime=0), "STORED")
        time.sleep(1)
        res = self.mc.get("perm_key")
        self.assertIn("perm_key", res)


if __name__ == "__main__":
    unittest.main()
