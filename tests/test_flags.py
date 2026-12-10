"""Test flag handling across numeric ranges."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestFlags(unittest.TestCase):
    """Verify 32-bit unsigned client flags round-trip without truncation."""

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

    def test_flag_ranges(self) -> None:
        """Verify boundary flag values from 0 through UINT32_MAX round-trip cleanly."""
        fset = [0, 123, 65535, 2147483647, 4294967295]
        for flags in fset:
            key = f"flag_key_{flags}"
            res = self.mc.set(key, "flagval", flags=flags)
            self.assertEqual(res, "STORED")

            data = self.mc.get(key)
            self.assertIn(key, data)
            val, got_flags = data[key]
            self.assertEqual(val, "flagval")
            self.assertEqual(got_flags, flags)


if __name__ == "__main__":
    unittest.main()
