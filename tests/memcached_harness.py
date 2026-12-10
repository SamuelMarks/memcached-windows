"""Cross-platform test harness for memcached.

Provides server process management, typed error handling, and protocol clients
(ASCII & Binary) without requiring Perl, Bash, or any third-party dependencies.
"""

from __future__ import annotations

import contextlib
import os
import socket
import struct
import subprocess
import sys
import time
from enum import Enum
from types import TracebackType
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    if sys.version_info >= (3, 11):
        from typing import Self
    else:
        from typing_extensions import Self


class HarnessErrorCode(Enum):
    """Typed error codes for the memcached Python test harness."""

    SERVER_EXITED_PREMATURELY = "SERVER_EXITED_PREMATURELY"
    STARTUP_TIMEOUT = "STARTUP_TIMEOUT"
    SOCKET_CLOSED = "SOCKET_CLOSED"
    PROTOCOL_ERROR = "PROTOCOL_ERROR"


class HarnessError(RuntimeError):
    """Unified typed exception raised by the memcached test harness."""

    def __init__(self, code: HarnessErrorCode, message: str) -> None:
        """Initialize a HarnessError with an explicit error enum code.

        :param code: Typed harness error code.
        :param message: Human-readable diagnostic description.
        """
        super().__init__(message)
        self.code: HarnessErrorCode = code


class HarnessTimeoutError(HarnessError, TimeoutError):
    """Typed timeout exception raised when server startup exceeds deadline."""

    def __init__(self, message: str) -> None:
        """Initialize a HarnessTimeoutError.

        :param message: Human-readable timeout message.
        """
        super().__init__(HarnessErrorCode.STARTUP_TIMEOUT, message)


class BinaryResponse(TypedDict):
    """Unpacked 24-byte memcached binary protocol response packet and payload."""

    magic: int
    opcode: int
    keylen: int
    extlen: int
    datatype: int
    status: int
    bodylen: int
    opaque: int
    cas: int
    extras: bytes
    key: bytes
    val: bytes


def find_free_port() -> int:
    """Allocate an ephemeral port on 127.0.0.1.

    :return: An available ephemeral TCP port number.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        addr: tuple[str, int] = s.getsockname()
        return int(addr[1])


def get_memcached_binary() -> str:
    """Locate the memcached executable.

    Checks the MEMCACHED_BIN environment variable and default filesystem locations.

    :return: Path to the memcached executable.
    """
    env_bin = os.environ.get("MEMCACHED_BIN")
    if env_bin and os.path.exists(env_bin):
        return env_bin

    candidates = [
        os.path.join(".", "memcached.exe"),
        os.path.join(".", "memcached"),
        os.path.join("build_msvc", "memcached.exe"),
        os.path.join("build_msvc_wine", "memcached.exe"),
        os.path.join("build_host", "memcached"),
        os.path.join("build", "memcached"),
        os.path.join(os.path.dirname(__file__), "..", "build_msvc", "memcached.exe"),
        os.path.join(os.path.dirname(__file__), "..", "build_host", "memcached"),
        os.path.join(os.path.dirname(__file__), "..", "build", "memcached"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return os.path.abspath(c)

    return "memcached.exe" if sys.platform == "win32" else "memcached"


def get_emulator() -> list[str]:
    """Return emulator command list when running Windows binaries on non-Windows.

    :return: List of command arguments representing the emulator, or an empty list.
    """
    emulator = os.environ.get("MEMCACHED_EMULATOR")
    if emulator:
        return [emulator]
    bin_path = get_memcached_binary()
    if bin_path.endswith(".exe") and sys.platform != "win32":
        return ["wine"]
    return []


class MemcachedServer:
    """Manages the lifecycle of a memcached server process."""

    def __init__(
        self,
        port: int | None = None,
        extra_args: list[str] | None = None,
    ) -> None:
        """Initialize a new MemcachedServer instance.

        :param port: TCP port for the server to bind to, or None to auto-allocate.
        :param extra_args: Additional command-line flags passed to memcached.
        """
        self.port: int = port if port is not None else find_free_port()
        self.extra_args: list[str] = list(extra_args) if extra_args is not None else []
        self.proc: subprocess.Popen[bytes] | None = None
        self.bin_path: str = get_memcached_binary()
        self.emulator: list[str] = get_emulator()

    def start(self, timeout: float = 15.0) -> Self:
        """Start the memcached daemon process and wait until socket accepts connections.

        :param timeout: Maximum time in seconds to wait for socket readiness.
        :return: self for chaining.
        :raises HarnessError: If memcached terminates prematurely.
        :raises HarnessTimeoutError: If memcached fails to listen within timeout.
        """
        root_args = (
            ["-u", "root"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []
        )
        cmd = [
            *self.emulator,
            self.bin_path,
            "-l",
            "127.0.0.1",
            "-p",
            str(self.port),
            "-U",
            "0",
            *root_args,
            *self.extra_args,
        ]

        env = os.environ.copy()
        env["WINEDEBUG"] = "-all"
        env["MVK_CONFIG_LOG_LEVEL"] = "0"

        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
        )

        start_time = time.time()
        connected = False
        while time.time() - start_time < timeout:
            if self.proc.poll() is not None:
                raise HarnessError(
                    HarnessErrorCode.SERVER_EXITED_PREMATURELY,
                    f"memcached exited prematurely with code {self.proc.returncode}",
                )
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(0.5)
                    s.connect(("127.0.0.1", self.port))
                    connected = True
                    break
            except (TimeoutError, ConnectionRefusedError, OSError):
                time.sleep(0.1)

        if not connected:
            self.stop()
            raise HarnessTimeoutError(
                f"Failed to connect to memcached on port {self.port} within {timeout}s"
            )
        return self

    def stop(self) -> None:
        """Stop the memcached process if active."""
        if self.proc is not None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=3)
            except (subprocess.SubprocessError, OSError):
                with contextlib.suppress(subprocess.SubprocessError, OSError):
                    self.proc.kill()
                    self.proc.wait(timeout=2)
            self.proc = None

    def __enter__(self) -> Self:
        """Enter context manager and start server.

        :return: Started MemcachedServer instance.
        """
        return self.start()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit context manager and stop server.

        :param exc_type: Exception type if raised.
        :param exc_val: Exception instance if raised.
        :param exc_tb: Traceback if raised.
        """
        self.stop()

    def client(self) -> MemcachedClient:
        """Create and connect a client to this server.

        :return: Connected MemcachedClient instance.
        """
        return MemcachedClient("127.0.0.1", self.port)


class MemcachedClient:
    """Socket client for interacting with memcached ASCII and binary protocols."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 11211,
        timeout: float = 5.0,
    ) -> None:
        """Initialize a new MemcachedClient and connect to the specified server.

        :param host: Server IP address or hostname.
        :param port: Server TCP port.
        :param timeout: Socket timeout in seconds.
        """
        self.host: str = host
        self.port: int = port
        self.timeout: float = timeout
        self.sock: socket.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(timeout)
        self.sock.connect((host, port))
        self._buf: bytes = b""
        self._closed: bool = False

    def close(self) -> None:
        """Close the underlying TCP socket connection."""
        if not self._closed:
            with contextlib.suppress(OSError):
                self.sock.close()
            self._closed = True

    def __enter__(self) -> Self:
        """Enter context manager returning self.

        :return: The client instance.
        """
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit context manager closing connection.

        :param exc_type: Exception type if raised.
        :param exc_val: Exception instance if raised.
        :param exc_tb: Traceback if raised.
        """
        self.close()

    def send_cmd(self, cmd_str: str | bytes) -> None:
        """Send a raw command string terminated with CRLF.

        :param cmd_str: Command string or bytes to transmit.
        """
        payload = cmd_str.encode("utf-8") if isinstance(cmd_str, str) else cmd_str
        if not payload.endswith(b"\r\n"):
            payload += b"\r\n"
        self.sock.sendall(payload)

    def readline(self) -> str:
        """Read a single CRLF-delimited line from the socket.

        :return: Decoded line without CRLF.
        """
        while b"\r\n" not in self._buf:
            try:
                chunk = self.sock.recv(4096)
            except TimeoutError:
                break
            if not chunk:
                break
            self._buf += chunk
        if b"\r\n" in self._buf:
            idx = self._buf.index(b"\r\n")
            line = self._buf[:idx]
            self._buf = self._buf[idx + 2 :]
            return line.decode("utf-8", errors="replace")
        line = self._buf
        self._buf = b""
        return line.decode("utf-8", errors="replace")

    def read_bytes(self, n: int) -> bytes:
        """Read exactly n bytes from the socket.

        :param n: Number of bytes to read.
        :return: Raw byte data read from the socket.
        """
        while len(self._buf) < n:
            try:
                chunk = self.sock.recv(max(4096, n - len(self._buf)))
            except TimeoutError:
                break
            if not chunk:
                break
            self._buf += chunk
        data = self._buf[:n]
        self._buf = self._buf[n:]
        return data

    def set(
        self,
        key: str,
        val: str | bytes,
        flags: int = 0,
        exptime: int = 0,
        noreply: bool = False,
    ) -> str | None:
        """Store an item via the ASCII set command.

        :param key: Item key.
        :param val: Item value.
        :param flags: Client flags.
        :param exptime: Expiration time in seconds.
        :param noreply: Whether to request noreply.
        :return: Response status (e.g. STORED), or None if noreply.
        """
        val_bytes = val.encode("utf-8") if isinstance(val, str) else bytes(val)
        cmd = f"set {key} {flags} {exptime} {len(val_bytes)}"
        if noreply:
            cmd += " noreply"
        self.send_cmd(cmd)
        self.sock.sendall(val_bytes + b"\r\n")
        if noreply:
            return None
        return self.readline().strip()

    def add(
        self,
        key: str,
        val: str | bytes,
        flags: int = 0,
        exptime: int = 0,
    ) -> str:
        """Store an item only if it does not already exist via ASCII add.

        :param key: Item key.
        :param val: Item value.
        :param flags: Client flags.
        :param exptime: Expiration time in seconds.
        :return: Response status (e.g. STORED or NOT_STORED).
        """
        val_bytes = val.encode("utf-8") if isinstance(val, str) else bytes(val)
        self.send_cmd(f"add {key} {flags} {exptime} {len(val_bytes)}")
        self.sock.sendall(val_bytes + b"\r\n")
        return self.readline().strip()

    def replace(
        self,
        key: str,
        val: str | bytes,
        flags: int = 0,
        exptime: int = 0,
    ) -> str:
        """Store an item only if it already exists via ASCII replace.

        :param key: Item key.
        :param val: Item value.
        :param flags: Client flags.
        :param exptime: Expiration time in seconds.
        :return: Response status (e.g. STORED or NOT_STORED).
        """
        val_bytes = val.encode("utf-8") if isinstance(val, str) else bytes(val)
        self.send_cmd(f"replace {key} {flags} {exptime} {len(val_bytes)}")
        self.sock.sendall(val_bytes + b"\r\n")
        return self.readline().strip()

    def append(self, key: str, val: str | bytes) -> str:
        """Append data to an existing item value via ASCII append.

        :param key: Item key.
        :param val: Value bytes/str to append.
        :return: Response status (e.g. STORED or NOT_STORED).
        """
        val_bytes = val.encode("utf-8") if isinstance(val, str) else bytes(val)
        self.send_cmd(f"append {key} 0 0 {len(val_bytes)}")
        self.sock.sendall(val_bytes + b"\r\n")
        return self.readline().strip()

    def prepend(self, key: str, val: str | bytes) -> str:
        """Prepend data to an existing item value via ASCII prepend.

        :param key: Item key.
        :param val: Value bytes/str to prepend.
        :return: Response status (e.g. STORED or NOT_STORED).
        """
        val_bytes = val.encode("utf-8") if isinstance(val, str) else bytes(val)
        self.send_cmd(f"prepend {key} 0 0 {len(val_bytes)}")
        self.sock.sendall(val_bytes + b"\r\n")
        return self.readline().strip()

    def cas(
        self,
        key: str,
        val: str | bytes,
        cas_id: int,
        flags: int = 0,
        exptime: int = 0,
    ) -> str:
        """Store an item conditionally using Compare-And-Swap (CAS).

        :param key: Item key.
        :param val: Item value.
        :param cas_id: Unique CAS token obtained from gets.
        :param flags: Client flags.
        :param exptime: Expiration time in seconds.
        :return: Response status (e.g. STORED or EXISTS).
        """
        val_bytes = val.encode("utf-8") if isinstance(val, str) else bytes(val)
        self.send_cmd(f"cas {key} {flags} {exptime} {len(val_bytes)} {cas_id}")
        self.sock.sendall(val_bytes + b"\r\n")
        return self.readline().strip()

    def get(self, *keys: str) -> dict[str, tuple[str, int]]:
        """Retrieve one or more keys.

        :param keys: Variable number of key strings to fetch.
        :return: Dictionary mapping key to tuple of (value_str, flags_int).
        """
        self.send_cmd(f"get {' '.join(keys)}")
        results: dict[str, tuple[str, int]] = {}
        while True:
            line = self.readline()
            if not line or line.startswith("END"):
                break
            parts = line.strip().split()
            if len(parts) >= 4 and parts[0] == "VALUE":
                k = parts[1]
                flags = int(parts[2])
                nbytes = int(parts[3])
                data = self.read_bytes(nbytes)
                self.read_bytes(2)
                results[k] = (data.decode("utf-8", errors="replace"), flags)
        return results

    def gets(self, *keys: str) -> dict[str, tuple[str, int, int]]:
        """Retrieve one or more keys with CAS identifiers.

        :param keys: Variable number of key strings to fetch.
        :return: Dictionary mapping key to tuple of (value_str, flags_int, cas_id).
        """
        self.send_cmd(f"gets {' '.join(keys)}")
        results: dict[str, tuple[str, int, int]] = {}
        while True:
            line = self.readline()
            if not line or line.startswith("END"):
                break
            parts = line.strip().split()
            if len(parts) >= 5 and parts[0] == "VALUE":
                k = parts[1]
                flags = int(parts[2])
                nbytes = int(parts[3])
                cas_id = int(parts[4])
                data = self.read_bytes(nbytes)
                self.read_bytes(2)
                results[k] = (data.decode("utf-8", errors="replace"), flags, cas_id)
        return results

    def delete(self, key: str) -> str:
        """Delete an item by key via ASCII delete.

        :param key: Key to delete.
        :return: Response status (e.g. DELETED or NOT_FOUND).
        """
        self.send_cmd(f"delete {key}")
        return self.readline().strip()

    def incr(self, key: str, value: int = 1) -> int | str:
        """Increment a numeric counter item via ASCII incr.

        :param key: Key of the counter.
        :param value: Amount to increment by.
        :return: New integer value of the counter, or error response string.
        """
        self.send_cmd(f"incr {key} {value}")
        res = self.readline().strip()
        try:
            return int(res)
        except ValueError:
            return res

    def decr(self, key: str, value: int = 1) -> int | str:
        """Decrement a numeric counter item via ASCII decr.

        :param key: Key of the counter.
        :param value: Amount to decrement by.
        :return: New integer value of the counter, or error response string.
        """
        self.send_cmd(f"decr {key} {value}")
        res = self.readline().strip()
        try:
            return int(res)
        except ValueError:
            return res

    def touch(self, key: str, exptime: int) -> str:
        """Update the expiration time of an existing item via ASCII touch.

        :param key: Item key.
        :param exptime: New expiration time in seconds.
        :return: Response status (TOUCHED or NOT_FOUND).
        """
        self.send_cmd(f"touch {key} {exptime}")
        return self.readline().strip()

    def stats(self, arg: str | None = None) -> dict[str, str]:
        """Query memcached operational statistics.

        :param arg: Subcommand argument (e.g. 'settings', 'slabs', 'items').
        :return: Dictionary mapping stat name to stat value.
        """
        cmd = f"stats {arg}" if arg else "stats"
        self.send_cmd(cmd)
        res: dict[str, str] = {}
        while True:
            line = self.readline()
            if not line or line.startswith("END"):
                break
            parts = line.strip().split(None, 2)
            if len(parts) == 3 and parts[0] == "STAT":
                res[parts[1]] = parts[2]
            elif len(parts) == 2 and parts[0] == "STAT":
                res[parts[1]] = ""
        return res

    def flush_all(self, delay: int = 0) -> str:
        """Invalidate all existing cache items immediately or after a delay.

        :param delay: Optional delay in seconds before invalidation.
        :return: Response status (OK).
        """
        cmd = f"flush_all {delay}" if delay else "flush_all"
        self.send_cmd(cmd)
        return self.readline().strip()

    def version(self) -> str:
        """Query server version.

        :return: Version string reported by memcached.
        """
        self.send_cmd("version")
        line = self.readline().strip()
        if line.startswith("VERSION "):
            return line[8:]
        return line

    def quit(self) -> None:
        """Send ASCII quit command and close the connection."""
        self.send_cmd("quit")
        self.close()

    def bin_send(
        self,
        opcode: int,
        key: bytes | str = b"",
        val: bytes | str = b"",
        extras: bytes = b"",
        cas: int = 0,
        opaque: int = 0,
    ) -> None:
        """Construct and send a binary protocol request packet.

        :param opcode: Binary protocol command opcode.
        :param key: Key bytes or string.
        :param val: Value bytes or string.
        :param extras: Optional binary extras payload.
        :param cas: Compare-and-swap token.
        :param opaque: Request tracking identifier.
        """
        key_bytes = key.encode("utf-8") if isinstance(key, str) else key
        val_bytes = val.encode("utf-8") if isinstance(val, str) else val

        extlen = len(extras)
        keylen = len(key_bytes)
        bodylen = extlen + keylen + len(val_bytes)
        magic = 0x80
        datatype = 0
        vbucket = 0

        header = struct.pack(
            "!BBHBBHIIQ",
            magic,
            opcode,
            keylen,
            extlen,
            datatype,
            vbucket,
            bodylen,
            opaque,
            cas,
        )
        packet = header + extras + key_bytes + val_bytes
        self.sock.sendall(packet)

    def bin_recv(self) -> BinaryResponse | None:
        """Receive and unpack a 24-byte binary protocol response packet and body.

        :return: Typed dictionary containing parsed binary response fields, or None on EOF.
        """
        header = self.read_bytes(24)
        if len(header) < 24:
            return None
        magic, opcode, keylen, extlen, datatype, status, bodylen, opaque, cas = (
            struct.unpack("!BBHBBHIIQ", header)
        )
        body = self.read_bytes(int(bodylen)) if int(bodylen) > 0 else b""
        ext_n = int(extlen)
        key_n = int(keylen)
        extras = body[:ext_n]
        key = body[ext_n : ext_n + key_n]
        val = body[ext_n + key_n :]
        return {
            "magic": int(magic),
            "opcode": int(opcode),
            "keylen": key_n,
            "extlen": ext_n,
            "datatype": int(datatype),
            "status": int(status),
            "bodylen": int(bodylen),
            "opaque": int(opaque),
            "cas": int(cas),
            "extras": extras,
            "key": key,
            "val": val,
        }
