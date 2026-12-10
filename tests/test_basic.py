"""Test core memcached ASCII protocol operations."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestBasicProtocol(unittest.TestCase):
    """Verify core memcached ASCII protocol storage, retrieval, and arithmetic commands."""

    server: ClassVar[MemcachedServer]
    mc: MemcachedClient

    @classmethod
    def setUpClass(cls) -> None:
        """Start a shared memcached server instance for the suite."""
        cls.server = MemcachedServer().start()

    @classmethod
    def tearDownClass(cls) -> None:
        """Stop the shared memcached server instance."""
        cls.server.stop()

    def setUp(self) -> None:
        """Open a fresh client socket before each test."""
        self.mc = self.server.client()

    def tearDown(self) -> None:
        """Close the client socket after each test."""
        self.mc.close()

    def test_version(self) -> None:
        """Verify server reports a non-empty 1.x version string."""
        v = self.mc.version()
        self.assertTrue(len(v) > 0)
        self.assertTrue("1.6" in v or "1." in v)

    def test_set_and_get(self) -> None:
        """Verify basic ASCII set followed by single-key get."""
        res = self.mc.set("foo", "fooval")
        self.assertEqual(res, "STORED")

        data = self.mc.get("foo")
        self.assertIn("foo", data)
        self.assertEqual(data["foo"][0], "fooval")

    def test_multiget(self) -> None:
        """Verify multi-key get returns present keys and omits missing keys."""
        self.mc.set("k1", "v1")
        self.mc.set("k2", "v2")
        self.mc.set("k3", "v3")

        data = self.mc.get("k1", "k2", "k3", "nonexistent")
        self.assertEqual(data.get("k1", ("", 0))[0], "v1")
        self.assertEqual(data.get("k2", ("", 0))[0], "v2")
        self.assertEqual(data.get("k3", ("", 0))[0], "v3")
        self.assertNotIn("nonexistent", data)

    def test_add_and_replace(self) -> None:
        """Verify add stores only missing keys and replace updates only existing keys."""
        self.mc.delete("add_key")
        res = self.mc.add("add_key", "initial_val")
        self.assertEqual(res, "STORED")

        res = self.mc.add("add_key", "new_val")
        self.assertEqual(res, "NOT_STORED")

        res = self.mc.replace("add_key", "replaced_val")
        self.assertEqual(res, "STORED")
        self.assertEqual(self.mc.get("add_key")["add_key"][0], "replaced_val")

        self.mc.delete("nonexistent_replace")
        res = self.mc.replace("nonexistent_replace", "val")
        self.assertEqual(res, "NOT_STORED")

    def test_delete(self) -> None:
        """Verify delete removes an item once and returns NOT_FOUND thereafter."""
        self.mc.set("del_key", "del_val")
        res = self.mc.delete("del_key")
        self.assertEqual(res, "DELETED")

        res = self.mc.delete("del_key")
        self.assertEqual(res, "NOT_FOUND")

    def test_append_prepend(self) -> None:
        """Verify append and prepend concatenate bytes around an existing item."""
        self.mc.set("ap_key", "middle")
        res = self.mc.append("ap_key", "_end")
        self.assertEqual(res, "STORED")

        res = self.mc.prepend("ap_key", "start_")
        self.assertEqual(res, "STORED")

        data = self.mc.get("ap_key")
        self.assertEqual(data["ap_key"][0], "start_middle_end")

    def test_incr_decr(self) -> None:
        """Verify incr, decr, and zero-floor underflow protection."""
        self.mc.set("num_key", "10")
        self.assertEqual(self.mc.incr("num_key", 5), 15)
        self.assertEqual(self.mc.decr("num_key", 3), 12)
        self.assertEqual(self.mc.decr("num_key", 100), 0)

    def test_stats(self) -> None:
        """Verify default stats output contains core server counters."""
        s = self.mc.stats()
        self.assertIn("version", s)
        self.assertIn("curr_connections", s)
        self.assertIn("cmd_get", s)
        self.assertIn("cmd_set", s)

    def test_flush_all(self) -> None:
        """Verify flush_all invalidates previously stored keys."""
        self.mc.set("flush_me", "data")
        self.assertIn("flush_me", self.mc.get("flush_me"))

        res = self.mc.flush_all()
        self.assertEqual(res, "OK")
        self.assertNotIn("flush_me", self.mc.get("flush_me"))


if __name__ == "__main__":
    unittest.main()
