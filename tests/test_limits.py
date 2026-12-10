"""Test item size limits and maximum key lengths."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestLimits(unittest.TestCase):
    """Verify maximum 250-byte key acceptance and >1 MiB item rejection."""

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

    def test_max_key_length(self) -> None:
        """Verify 250-byte keys store cleanly while 251-byte keys are rejected."""
        max_key = "k" * 250
        res = self.mc.set(max_key, "val")
        self.assertEqual(res, "STORED")
        self.assertEqual(self.mc.get(max_key)[max_key][0], "val")

        too_long_key = "k" * 251
        self.mc.send_cmd(f"set {too_long_key} 0 0 3\r\nval\r\n")
        res = self.mc.readline().strip()
        self.assertTrue("CLIENT_ERROR" in res or "ERROR" in res)

    def test_oversized_value(self) -> None:
        """Verify payloads exceeding the default 1 MiB item limit are rejected."""
        oversized = "x" * (1024 * 1024 + 1024)
        self.mc.send_cmd(f"set over_key 0 0 {len(oversized)}\r\n{oversized}\r\n")
        res = self.mc.readline().strip()
        self.assertTrue(
            "SERVER_ERROR" in res or "CLIENT_ERROR" in res or "ERROR" in res
        )


if __name__ == "__main__":
    unittest.main()
