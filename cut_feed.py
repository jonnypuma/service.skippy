# -*- coding: utf-8 -*-
"""Lets ffmpeg read a file that only Kodi can open (``nfs://``, ``smb://`` ...).

ffmpeg on CoreELEC knows neither protocol, and a pipe cannot jump. So for the seconds one search takes,
a small web server on this device (127.0.0.1, a free port, a random name nobody else knows) hands ffmpeg the
bytes it asks for, read through Kodi's own file access. It serves that one file, to this device only, and
stops with the search.

Nothing here imports Kodi until a file is opened, so tests can pass their own ``opener``.
"""
from __future__ import annotations

import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

CHUNK = 512 * 1024
# What Kodi reads through its own file access. Anything else with "://" (a stream, a plugin, a disc) is left alone.
NETWORK = ("nfs://", "smb://", "sftp://", "ftp://", "ftps://", "dav://", "davs://")


def is_network(path) -> bool:
    return str(path or "").lower().startswith(NETWORK)


def is_readable(path) -> bool:
    """A plain file of this device, or one on the network. Not a stream, a plugin, a disc or several files in one."""
    text = str(path or "").strip()
    if not text or text.lower().endswith((".iso", ".img", ".strm", ".bdmv", ".ifo", ".pvr", ".m3u8")):
        return False
    return is_network(text) or "://" not in text


class _KodiFile:
    """The two things the server needs of a file, on top of ``xbmcvfs.File``."""

    def __init__(self, path):
        import xbmcvfs  # late: unit tests load this module without Kodi

        self._file = xbmcvfs.File(path)
        self.size = int(self._file.size() or 0)

    def read_at(self, offset, count) -> bytes:
        self._file.seek(int(offset), 0)
        return bytes(self._file.readBytes(int(count)))

    def close(self):
        self._file.close()


def parse_range(header, size):
    """``bytes=a-b`` -> (first, last), or None for a range that is not in the file. No header = the whole file."""
    if not header:
        return (0, size - 1) if size > 0 else None
    match = re.match(r"^\s*bytes\s*=\s*(\d*)\s*-\s*(\d*)\s*$", header)
    if not match or not (match.group(1) or match.group(2)) or size <= 0:
        return None
    if not match.group(1):  # the last n bytes
        count = int(match.group(2))
        return (max(0, size - count), size - 1) if count else None
    first = int(match.group(1))
    last = min(int(match.group(2)), size - 1) if match.group(2) else size - 1
    return (first, last) if first <= last else None


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30

    def log_message(self, *args):  # not a word per request in Kodi's log
        pass

    def do_HEAD(self):
        self._answer(False)

    def do_GET(self):
        self._answer(True)

    def _answer(self, with_body):
        self.close_connection = True
        feed = self.server.feed
        if self.path != feed.route or feed.closing:
            self.send_error(404)
            return
        source = None
        try:
            source = feed.opener(feed.path)
            span = parse_range(self.headers.get("Range"), source.size)
            if span is None:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % source.size)
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "close")
                self.end_headers()
                return
            first, last = span
            self.send_response(206 if self.headers.get("Range") else 200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(last - first + 1))
            if self.headers.get("Range"):
                self.send_header("Content-Range", "bytes %d-%d/%d" % (first, last, source.size))
            self.send_header("Connection", "close")
            self.end_headers()
            at = first
            while with_body and at <= last and not feed.closing:
                data = source.read_at(at, min(CHUNK, last - at + 1))
                if not data:
                    break
                self.wfile.write(data)
                at += len(data)
                feed.sent += len(data)
        except (ConnectionError, OSError, ValueError):
            pass  # ffmpeg has what it wants and hangs up in the middle: that is how it jumps
        finally:
            if source is not None:
                try:
                    source.close()
                except Exception:
                    pass


class _Server(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    block_on_close = False
    allow_reuse_address = False

    def handle_error(self, request, client_address):
        pass


class Feed:
    """``with Feed(path) as feed: run ffmpeg on feed.address``. A plain file is given to ffmpeg as it is."""

    def __init__(self, path, opener=None):
        self.path = path
        self.opener = opener or _KodiFile
        self.address = path
        self.closing = False
        self.sent = 0
        self.route = ""
        self._server = None

    def __enter__(self):
        if is_network(self.path):
            self.route = "/%s" % secrets.token_urlsafe(16)
            self._server = _Server(("127.0.0.1", 0), _Handler)
            self._server.feed = self
            threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
            self.address = "http://127.0.0.1:%d%s" % (self._server.server_address[1], self.route)
        return self

    def __exit__(self, *_exc):
        self.closing = True
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        return False
