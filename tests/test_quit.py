"""Test quit command clean connection termination."""

from __future__ import annotations

import os
import sys
import unittest
from typing import ClassVar

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import MemcachedServer


class TestQuit(unittest.TestCase):
    """Verify ASCII quit cleanly closes the server side of the TCP connection."""

    server: ClassVar[MemcachedServer]

    @classmethod
    def setUpClass(cls) -> None:
        """Start a shared memcached server instance."""
        cls.server = MemcachedServer().start()

    @classmethod
    def tearDownClass(cls) -> None:
        """Stop the shared memcached server instance."""
        cls.server.stop()

    def test_quit_command(self) -> None:
        """Verify sending quit on an idle connection yields EOF."""
        mc = self.server.client()
        mc.send_cmd("quit")
        res = mc.sock.recv(1024)
        self.assertEqual(res, b"")
        mc.close()

    def test_quit_after_operations(self) -> None:
        """Verify sending quit after set and get yields clean EOF."""
        mc = self.server.client()
        self.assertEqual(mc.set("qkey", "qval"), "STORED")
        self.assertIn("qkey", mc.get("qkey"))
        mc.send_cmd("quit")
        res = mc.sock.recv(1024)
        self.assertEqual(res, b"")
        mc.close()


if __name__ == "__main__":
    unittest.main()
