"""Test touch TTL renewal commands."""

from __future__ import annotations

import os
import sys
import time
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestTouch(unittest.TestCase):
    """Verify ASCII touch extends active item TTLs and returns NOT_FOUND for missing keys."""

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

    def test_touch_extends_ttl(self) -> None:
        """Verify touching a 2s-TTL key to 10s keeps it alive past 2.5 seconds."""
        self.assertEqual(self.mc.set("touch_key", "val", exptime=2), "STORED")
        self.assertEqual(self.mc.touch("touch_key", 10), "TOUCHED")

        time.sleep(2.5)

        res = self.mc.get("touch_key")
        self.assertIn("touch_key", res)
        self.assertEqual(res["touch_key"][0], "val")

    def test_touch_nonexistent(self) -> None:
        """Verify touching a missing key returns NOT_FOUND."""
        self.assertEqual(self.mc.touch("nonexistent_touch_key", 10), "NOT_FOUND")


if __name__ == "__main__":
    unittest.main()
