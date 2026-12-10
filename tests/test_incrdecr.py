"""Test arithmetic increment and decrement operations."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestIncrDecr(unittest.TestCase):
    """Verify counter incr/decr progression, underflow floor, missing keys, and non-numeric rejections."""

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

    def test_incr_decr_flow(self) -> None:
        """Verify sequential increments, decrements, and clamping at zero."""
        self.assertEqual(self.mc.set("counter", "0"), "STORED")
        self.assertEqual(self.mc.incr("counter", 1), 1)
        self.assertEqual(self.mc.incr("counter", 99), 100)
        self.assertEqual(self.mc.decr("counter", 30), 70)
        self.assertEqual(self.mc.decr("counter", 70), 0)
        self.assertEqual(self.mc.decr("counter", 5), 0)

    def test_incr_nonexistent(self) -> None:
        """Verify incr and decr return NOT_FOUND when the target key is absent."""
        self.assertEqual(self.mc.incr("nonexistent_counter", 1), "NOT_FOUND")
        self.assertEqual(self.mc.decr("nonexistent_counter", 1), "NOT_FOUND")

    def test_incr_non_numeric(self) -> None:
        """Verify incr on a non-numeric payload returns CLIENT_ERROR."""
        self.assertEqual(self.mc.set("text_val", "hello"), "STORED")
        res = self.mc.incr("text_val", 1)
        self.assertIn("CLIENT_ERROR", str(res))


if __name__ == "__main__":
    unittest.main()
