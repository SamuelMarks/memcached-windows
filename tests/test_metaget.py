"""Test meta command protocol (mg, ms, md)."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestMetaGet(unittest.TestCase):
    """Verify meta protocol set (ms), get (mg), and delete (md) commands."""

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

    def test_meta_set_and_get(self) -> None:
        """Verify ms stores a key with TTL flag and mg retrieves value, size, and CAS."""
        self.mc.send_cmd("ms mg_key 5 T3600\r\nhello\r\n")
        res = self.mc.readline().strip()
        self.assertTrue(res.startswith("HD"))

        self.mc.send_cmd("mg mg_key v s c\r\n")
        line = self.mc.readline().strip()
        self.assertTrue(line.startswith("VA 5"))
        val = self.mc.readline().strip()
        self.assertEqual(val, "hello")

    def test_meta_delete(self) -> None:
        """Verify md deletes an existing item and subsequent mg returns EN."""
        self.mc.set("md_key", "val")
        self.mc.send_cmd("md md_key\r\n")
        res = self.mc.readline().strip()
        self.assertTrue(res.startswith("HD"))

        self.mc.send_cmd("mg md_key\r\n")
        res = self.mc.readline().strip()
        self.assertTrue(res.startswith("EN"))


if __name__ == "__main__":
    unittest.main()
