"""Tests du contrat HTTP FastAPI."""

from pathlib import Path
import tempfile
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from autopodcast.api.app import API_PREFIX, create_app
from autopodcast.application.errors import ApplicationError
from autopodcast.config.settings import Settings


def _build_client() -> TestClient:
    app = create_app(Settings(data_dir=Path(tempfile.mkdtemp())))

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret interne /home/x")

    @app.get("/business")
    def business() -> None:
        raise ApplicationError("rule_violation", "Règle violée.")

    @app.get("/typed/{number}")
    def typed(number: int) -> dict[str, int]:
        return {"number": number}

    return TestClient(app, raise_server_exceptions=False)


class HealthApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = _build_client()

    def test_app_factory_returns_fastapi_app(self) -> None:
        self.assertIsInstance(create_app(Settings()), FastAPI)

    def test_favicon_request_returns_no_content(self) -> None:
        response = self.client.get("/favicon.ico")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")

    def test_health_endpoint_returns_service_status(self) -> None:
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("application/json"))
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["service"], "auto-podcast-backend")
        self.assertEqual(set(payload), {"status", "service", "version"})

    def test_api_index_lists_available_endpoints(self) -> None:
        response = self.client.get("/api/v1")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["name"], "Auto Podcast API")
        self.assertEqual(payload["api_version"], "v1")
        paths = {(e["method"], e["path"]) for e in payload["endpoints"]}
        # Contrat initial préservé…
        self.assertLessEqual(
            {
                ("GET", "/api/v1"),
                ("GET", "/api/v1/health"),
                ("GET", "/api/v1/profiles"),
                ("GET", "/api/v1/episodes"),
                ("POST", "/api/v1/episodes"),
                ("GET", "/api/v1/episodes/{episode_id}"),
                ("GET", "/api/v1/episodes/{episode_id}/media"),
                ("POST", "/api/v1/episodes/{episode_id}/media/voice-off"),
                ("POST", "/api/v1/episodes/{episode_id}/voice-off/segmentation"),
                ("GET", "/api/v1/tasks/{task_id}"),
            },
            paths,
        )
        # …et extensions documentées de la première version complète.
        self.assertLessEqual(
            {
                ("POST", "/api/v1/episodes/{episode_id}/media"),
                ("POST", "/api/v1/episodes/{episode_id}/analysis"),
                ("POST", "/api/v1/episodes/{episode_id}/montage"),
                ("GET", "/api/v1/episodes/{episode_id}/timeline"),
                ("GET", "/api/v1/episodes/{episode_id}/audio/montage"),
                ("GET", "/api/v1/episodes/{episode_id}/settings"),
                ("PUT", "/api/v1/episodes/{episode_id}/settings"),
            },
            paths,
        )

    def test_unknown_route_returns_json_404(self) -> None:
        response = self.client.get("/api/v1/unknown")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "not_found")

    def test_wrong_method_returns_json_405_with_allow(self) -> None:
        response = self.client.post("/api/v1/health")
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json()["error"]["code"], "method_not_allowed")
        self.assertIn("GET", response.headers["allow"])

    def test_validation_error_returns_422_json(self) -> None:
        response = self.client.get("/typed/abc")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "validation_error")

    def test_application_error_returns_400_json(self) -> None:
        response = self.client.get("/business")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(), {"error": {"code": "rule_violation", "message": "Règle violée."}}
        )

    def test_unexpected_error_returns_500_without_leaking_details(self) -> None:
        response = self.client.get("/boom")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["error"]["code"], "internal_server_error")
        self.assertNotIn("secret", response.text)

    def test_openapi_documentation_is_exposed(self) -> None:
        schema = self.client.get(f"{API_PREFIX}/openapi.json")
        self.assertEqual(schema.status_code, 200)
        self.assertIn("/api/v1/health", schema.json()["paths"])
        self.assertEqual(self.client.get(f"{API_PREFIX}/docs").status_code, 200)

    def test_trailing_slash_is_accepted_without_redirect(self) -> None:
        for path in ("/api/v1/", "/api/v1/health/"):
            response = self.client.get(path, follow_redirects=False)
            self.assertEqual(response.status_code, 200, path)

    def test_frontend_shell_is_served_under_app(self) -> None:
        response = self.client.get("/app/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Auto Podcast", response.text)
        self.assertEqual(self.client.get("/app/js/app.js").status_code, 200)

    def test_default_settings_listen_on_all_interfaces(self) -> None:
        settings = Settings()
        self.assertEqual((settings.host, settings.port), ("0.0.0.0", 8765))


if __name__ == "__main__":
    unittest.main()
