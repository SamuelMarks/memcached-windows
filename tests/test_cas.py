"""Test compare-and-swap (CAS) protocol operations."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestCas(unittest.TestCase):
    """Verify gets/cas token issuance, optimistic updates, stale rejection, and missing keys."""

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

    def test_cas_workflow(self) -> None:
        """Verify full CAS lifecycle across matching, stale, overwritten, and absent tokens."""
        self.assertEqual(self.mc.set("cas_key", "val1"), "STORED")

        res = self.mc.gets("cas_key")
        self.assertIn("cas_key", res)
        val, _flags, cas_id = res["cas_key"]
        self.assertEqual(val, "val1")
        self.assertTrue(cas_id > 0)

        self.assertEqual(self.mc.cas("cas_key", "val2", cas_id), "STORED")
        val, _flags2, cas_id2 = self.mc.gets("cas_key")["cas_key"]
        self.assertEqual(val, "val2")
        self.assertNotEqual(cas_id, cas_id2)

        self.assertEqual(self.mc.cas("cas_key", "val3", cas_id), "EXISTS")

        self.assertEqual(self.mc.set("cas_key", "val4"), "STORED")
        val, _flags3, _cas_id3 = self.mc.gets("cas_key")["cas_key"]
        self.assertEqual(val, "val4")

        self.assertEqual(self.mc.cas("nonexistent_cas", "v", 12345), "NOT_FOUND")


if __name__ == "__main__":
    unittest.main()
