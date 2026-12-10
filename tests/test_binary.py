"""Test memcached binary protocol commands."""

from __future__ import annotations

import os
import struct
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import BinaryResponse, MemcachedClient, MemcachedServer


class TestBinaryProtocol(unittest.TestCase):
    """Verify binary protocol NOOP, VERSION, SET, GET, ADD, REPLACE, DELETE, and FLUSH."""

    server: ClassVar[MemcachedServer]
    mc: MemcachedClient

    @classmethod
    def setUpClass(cls) -> None:
        """Start a shared memcached server instance for binary protocol tests."""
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

    def _recv_checked(self) -> BinaryResponse:
        """Receive a binary response and assert it is non-null.

        :return: Parsed binary response dictionary.
        """
        resp = self.mc.bin_recv()
        if resp is None:
            self.fail("Expected binary response packet, got EOF")
        return resp

    def test_bin_noop(self) -> None:
        """Verify binary NOOP (0x0A) echoes status 0x00."""
        self.mc.bin_send(0x0A)
        resp = self._recv_checked()
        self.assertEqual(resp["opcode"], 0x0A)
        self.assertEqual(resp["status"], 0x00)

    def test_bin_version(self) -> None:
        """Verify binary VERSION (0x0B) returns non-empty version payload."""
        self.mc.bin_send(0x0B)
        resp = self._recv_checked()
        self.assertEqual(resp["opcode"], 0x0B)
        self.assertEqual(resp["status"], 0x00)
        self.assertTrue(len(resp["val"]) > 0)

    def test_bin_set_and_get(self) -> None:
        """Verify binary SET (0x01) and GET (0x00) for hit and miss cases."""
        extras = struct.pack("!II", 0, 0)
        self.mc.bin_send(0x01, key=b"bin_k1", val=b"bin_v1", extras=extras)
        resp = self._recv_checked()
        self.assertEqual(resp["opcode"], 0x01)
        self.assertEqual(resp["status"], 0x00)
        self.assertTrue(resp["cas"] > 0)

        self.mc.bin_send(0x00, key=b"bin_k1")
        resp = self._recv_checked()
        self.assertEqual(resp["opcode"], 0x00)
        self.assertEqual(resp["status"], 0x00)
        self.assertEqual(resp["val"], b"bin_v1")

        self.mc.bin_send(0x00, key=b"nonexistent_bin_key")
        resp = self._recv_checked()
        self.assertEqual(resp["status"], 0x01)

    def test_bin_delete(self) -> None:
        """Verify binary DELETE (0x04) removes an item and returns KEY_ENOENT on repeat."""
        extras = struct.pack("!II", 0, 0)
        self.mc.bin_send(0x01, key=b"del_bink", val=b"del_val", extras=extras)
        resp = self._recv_checked()
        self.assertEqual(resp["status"], 0x00)

        self.mc.bin_send(0x04, key=b"del_bink")
        resp = self._recv_checked()
        self.assertEqual(resp["opcode"], 0x04)
        self.assertEqual(resp["status"], 0x00)

        self.mc.bin_send(0x04, key=b"del_bink")
        resp = self._recv_checked()
        self.assertEqual(resp["status"], 0x01)

    def test_bin_add_and_replace(self) -> None:
        """Verify binary ADD (0x02) and REPLACE (0x03) semantics."""
        extras = struct.pack("!II", 0, 0)
        self.mc.bin_send(0x02, key=b"add_bink", val=b"val1", extras=extras)
        resp = self._recv_checked()
        self.assertEqual(resp["status"], 0x00)

        self.mc.bin_send(0x02, key=b"add_bink", val=b"val2", extras=extras)
        resp = self._recv_checked()
        self.assertEqual(resp["status"], 0x02)

        self.mc.bin_send(0x03, key=b"add_bink", val=b"val3", extras=extras)
        resp = self._recv_checked()
        self.assertEqual(resp["status"], 0x00)

        self.mc.bin_send(0x00, key=b"add_bink")
        resp = self._recv_checked()
        self.assertEqual(resp["val"], b"val3")

    def test_bin_flush(self) -> None:
        """Verify binary FLUSH (0x08) clears stored items."""
        extras = struct.pack("!II", 0, 0)
        self.mc.bin_send(0x01, key=b"fl_bink", val=b"fl_val", extras=extras)
        self.assertEqual(self._recv_checked()["status"], 0x00)

        self.mc.bin_send(0x08)
        resp = self._recv_checked()
        self.assertEqual(resp["opcode"], 0x08)
        self.assertEqual(resp["status"], 0x00)

        self.mc.bin_send(0x00, key=b"fl_bink")
        resp = self._recv_checked()
        self.assertEqual(resp["status"], 0x01)


if __name__ == "__main__":
    unittest.main()
