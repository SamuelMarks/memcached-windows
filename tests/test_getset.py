"""Test get/set operations, pipelining, and binary payload safety."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedClient, MemcachedServer


class TestGetSet(unittest.TestCase):
    """Verify ASCII get/set with empty payloads, whitespace, raw NUL/CRLF bytes, and pipelining."""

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

    def test_basic_set_get(self) -> None:
        """Verify basic key-value set and retrieval."""
        self.assertEqual(self.mc.set("k_basic", "val_basic"), "STORED")
        res = self.mc.get("k_basic")
        self.assertEqual(res["k_basic"][0], "val_basic")

    def test_empty_value(self) -> None:
        """Verify zero-byte payload storage and retrieval."""
        self.assertEqual(self.mc.set("empty_k", ""), "STORED")
        res = self.mc.get("empty_k")
        self.assertEqual(res["empty_k"][0], "")

    def test_whitespace_in_value(self) -> None:
        """Verify tabs and multiple spaces in values are preserved verbatim."""
        val = "line1\tline2   end"
        self.assertEqual(self.mc.set("complex_v", val), "STORED")
        res = self.mc.get("complex_v")
        self.assertEqual(res["complex_v"][0], val)

    def test_binary_characters_in_value(self) -> None:
        """Verify embedded NUL, LF, CR, and high-bit bytes round-trip intact."""
        val = bytes([0, 1, 2, 255, 128, 64, 0, 10, 13, 0])
        self.assertEqual(self.mc.set("bin_val", val), "STORED")
        self.mc.send_cmd("get bin_val")
        line = self.mc.readline()
        parts = line.strip().split()
        self.assertEqual(parts[0], "VALUE")
        nbytes = int(parts[3])
        data = self.mc.read_bytes(nbytes)
        self.mc.read_bytes(2)

        self.mc.readline()
        self.assertEqual(data, val)

    def test_pipelining(self) -> None:
        """Verify back-to-back pipelined set and multi-get commands in one sendall."""
        cmds = (
            b"set pipe1 0 0 4\r\nval1\r\nset pipe2 0 0 4\r\nval2\r\nget pipe1 pipe2\r\n"
        )
        self.mc.sock.sendall(cmds)
        self.assertEqual(self.mc.readline().strip(), "STORED")
        self.assertEqual(self.mc.readline().strip(), "STORED")
        res: dict[str, str] = {}
        while True:
            line = self.mc.readline().strip()
            if not line or line == "END":
                break
            parts = line.split()
            if len(parts) >= 4 and parts[0] == "VALUE":
                k = parts[1]
                nbytes = int(parts[3])
                data = self.mc.read_bytes(nbytes)
                self.mc.read_bytes(2)
                res[k] = data.decode("utf-8")
        self.assertEqual(res["pipe1"], "val1")
        self.assertEqual(res["pipe2"], "val2")


if __name__ == "__main__":
    unittest.main()
