"""Test server command-line options and startup validation."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from memcached_harness import (
    MemcachedServer,
    find_free_port,
    get_emulator,
    get_memcached_binary,
)


class TestStartup(unittest.TestCase):
    """Verify daemon startup defaults, CLI flag rejection, help output, and custom maxconns."""

    def test_default_startup(self) -> None:
        """Verify server starts cleanly with default options and responds to version."""
        server = MemcachedServer()
        server.start()
        with server.client() as mc:
            self.assertTrue(len(mc.version()) > 0)
        server.stop()

    def test_illegal_threads(self) -> None:
        """Verify passing -t 0 exits with a non-zero return code."""
        cmd = [*get_emulator(), get_memcached_binary(), "-t", "0"]
        proc = subprocess.run(cmd, capture_output=True, check=False)
        self.assertNotEqual(proc.returncode, 0)

    def test_help(self) -> None:
        """Verify passing -h outputs usage help mentioning -p or memcached."""
        cmd = [*get_emulator(), get_memcached_binary(), "-h"]
        proc = subprocess.run(cmd, capture_output=True, check=False)
        out = (proc.stdout + proc.stderr).decode("utf-8", errors="replace")
        self.assertTrue("-p" in out or "memcached" in out)

    def test_custom_maxconns(self) -> None:
        """Verify passing -c 512 configures maxconns=512 in stats settings."""
        port = find_free_port()
        server = MemcachedServer(port=port, extra_args=["-c", "512"])
        server.start()
        with server.client() as mc:
            st = mc.stats("settings")
            self.assertEqual(st.get("maxconns"), "512")
        server.stop()


if __name__ == "__main__":
    unittest.main()
