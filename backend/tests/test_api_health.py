"""Tests du contrat HTTP initial."""

import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from autopodcast.api.http_server import ApiServer
from autopodcast.api.routes import build_router


class HealthApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ApiServer(("127.0.0.1", 0), build_router())
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_health_endpoint_returns_service_status(self) -> None:
        with urlopen(f"{self.base_url}/api/v1/health", timeout=2) as response:
            self.assertEqual(response.status, 200)
            payload = json.loads(response.read().decode("utf-8"))

        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["service"], "auto-podcast-backend")
        self.assertIn("version", payload)

    def test_api_index_lists_available_endpoints(self) -> None:
        with urlopen(f"{self.base_url}/api/v1", timeout=2) as response:
            payload = json.loads(response.read().decode("utf-8"))

        self.assertEqual(payload["api_version"], "v1")
        paths = {item["path"] for item in payload["endpoints"]}
        self.assertIn("/api/v1/health", paths)

    def test_unknown_route_returns_json_404(self) -> None:
        with self.assertRaises(HTTPError) as error:
            urlopen(f"{self.base_url}/api/v1/unknown", timeout=2)

        self.assertEqual(error.exception.code, 404)
        payload = json.loads(error.exception.read().decode("utf-8"))
        self.assertEqual(payload["error"]["code"], "not_found")

    def test_wrong_method_returns_json_405(self) -> None:
        with self.assertRaises(HTTPError) as error:
            from urllib.request import Request

            request = Request(
                f"{self.base_url}/api/v1/health",
                data=b"",
                method="POST",
            )
            urlopen(request, timeout=2)

        self.assertEqual(error.exception.code, 405)
        self.assertEqual(error.exception.headers.get("Allow"), "GET")


if __name__ == "__main__":
    unittest.main()
