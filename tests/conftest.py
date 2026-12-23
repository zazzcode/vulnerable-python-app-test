import copy
import gzip
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import brotli
import pytest

import app as application

PLAIN_TEXT = "h\u00e9llo w\u00f6rld, \u00fcn\u00efcode text \u00e7\u00e0"


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch):
    """The proxy settings of the computer must not decide the result."""
    for name in ("http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")


@pytest.fixture
def client(monkeypatch, tmp_path):
    """A test client with its own users and its own uploads folder."""
    (tmp_path / "uploads").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(application, "users", copy.deepcopy(application.users))
    return application.app.test_client()


class RemoteSite(BaseHTTPRequestHandler):
    """A stand-in for an outside web site, good and bad answers included."""

    def do_GET(self):
        getattr(self, "send_" + self.path.strip("/").replace("-", "_"))()

    def answer(self, body, status=200, **headers):
        self.send_response(status)
        headers.setdefault("Content_Length", str(len(body)))
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        self.wfile.write(body)

    def send_text(self):
        self.answer(PLAIN_TEXT.encode("utf-8"), Content_Type="text/plain; charset=utf-8")

    def send_no_charset(self):
        self.answer(PLAIN_TEXT.encode("latin-1"), Content_Type="application/octet-stream")

    def send_brotli(self):
        self.answer(brotli.compress(PLAIN_TEXT.encode("utf-8")),
                    Content_Type="text/plain; charset=utf-8", Content_Encoding="br")

    def send_broken_brotli(self):
        self.answer(b"not brotli at all", Content_Type="text/plain", Content_Encoding="br")

    def send_five_times(self):
        self.send_compressed(5)

    def send_six_times(self):
        self.send_compressed(6)

    def send_compressed(self, times):
        body = PLAIN_TEXT.encode("utf-8")
        for _ in range(times):
            body = gzip.compress(body)
        self.answer(body, Content_Type="text/plain; charset=utf-8",
                    Content_Encoding=", ".join(["gzip"] * times))

    def send_headers(self):
        self.answer(json.dumps(dict(self.headers.items())).encode())

    def send_moved(self):
        self.answer(b"", status=302, Location="/text")

    def send_loop(self):
        self.answer(b"", status=302, Location="/loop")

    def send_error_page(self):
        self.answer(b"out of order", status=503, Content_Type="text/plain; charset=utf-8")

    def send_late(self):
        time.sleep(0.3)
        self.answer(b"late", Content_Type="text/plain; charset=utf-8")

    def send_cut_off(self):
        self.answer(b"only a part", Content_Length="1000", Content_Type="text/plain; charset=utf-8")
        self.close_connection = True

    def send_no_http(self):
        self.wfile.write(b"this is no HTTP answer\r\n\r\n")
        self.close_connection = True

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def remote_site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), RemoteSite)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()
