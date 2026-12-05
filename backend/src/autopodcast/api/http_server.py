"""Adaptateur HTTP basé uniquement sur la bibliothèque standard."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from typing import cast
from urllib.parse import urlsplit

from autopodcast.api.router import Router
from autopodcast.api.response import ApiResponse


logger = logging.getLogger(__name__)


class ApiRequestHandler(BaseHTTPRequestHandler):
    """Transforme les requêtes HTTP en appels au routeur."""

    server: "ApiServer"
    server_version = "AutoPodcastAPI/0.1"
    sys_version = ""

    def do_GET(self) -> None:
        self._dispatch()

    def do_POST(self) -> None:
        self._dispatch()

    def do_PUT(self) -> None:
        self._dispatch()

    def do_PATCH(self) -> None:
        self._dispatch()

    def do_DELETE(self) -> None:
        self._dispatch()

    def _dispatch(self) -> None:
        path = urlsplit(self.path).path
        try:
            response = self.server.router.dispatch(self.command, path)
        except Exception:
            logger.exception("Erreur inattendue pendant le traitement de %s %s", self.command, path)
            response = ApiResponse(
                status_code=500,
                body={
                    "error": {
                        "code": "internal_server_error",
                        "message": "Une erreur interne est survenue.",
                    }
                },
            )
        self._write_json(response)

    def _write_json(self, response: ApiResponse) -> None:
        payload = json.dumps(
            response.body,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        self.send_response(response.status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")

        for name, value in response.headers.items():
            self.send_header(name, value)

        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format_string: str, *args: object) -> None:
        logger.info("%s - %s", self.address_string(), format_string % args)


class ApiServer(ThreadingHTTPServer):
    """Serveur HTTP concurrent avec routeur injecté."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], router: Router) -> None:
        self.router = router
        super().__init__(server_address, ApiRequestHandler)
