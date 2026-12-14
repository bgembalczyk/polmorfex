"""Localhost HTTP server for the exported graph pages."""

from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import override
from urllib.parse import urlsplit

import ipysigma

DEFAULT_SERVE_HOST = "127.0.0.1"
DEFAULT_SERVE_PORT = 8000


def _ipysigma_bundle_path() -> Path:
    return Path(ipysigma.__file__).parent / "nbextension" / "index.js"


def create_graphs_server(
    directory: Path,
    *,
    host: str = DEFAULT_SERVE_HOST,
    port: int = DEFAULT_SERVE_PORT,
) -> ThreadingHTTPServer:
    """Create a localhost HTTP server serving graphs and ipysigma.js."""
    root_dir = str(directory.resolve())
    bundle_bytes = _ipysigma_bundle_path().read_bytes()

    class _GraphsHandler(SimpleHTTPRequestHandler):
        @override
        def do_GET(self) -> None:
            req_path = urlsplit(self.path).path
            if req_path == "/ipysigma.js":
                self.send_response(HTTPStatus.OK)
                self.send_header(
                    "Content-Type",
                    "application/javascript; charset=utf-8",
                )
                self.send_header("Content-Length", str(len(bundle_bytes)))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                self.wfile.write(bundle_bytes)
                return
            if req_path == "/favicon.ico":
                self.send_response(HTTPStatus.NO_CONTENT)
                self.end_headers()
                return
            super().do_GET()

    handler = partial(_GraphsHandler, directory=root_dir)
    return ThreadingHTTPServer((host, port), handler)
