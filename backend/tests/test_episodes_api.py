"""Tests du contrat HTTP des épisodes et des profils."""

from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient

from autopodcast.api.app import create_app
from autopodcast.config.settings import Settings

PROFILE = "alternance-voix-chants"


class EpisodesApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.client = TestClient(create_app(Settings(data_dir=Path(self.tmp.name))))

    def test_profiles_lists_both_supported_profiles(self) -> None:
        payload = self.client.get("/api/v1/profiles").json()
        self.assertEqual(
            [p["id"] for p in payload],
            ["alternance-voix-chants", "sessions-voix-off"],
        )

    def test_create_then_get_and_list(self) -> None:
        created = self.client.post("/api/v1/episodes", json={"title": "  Émission   12 ", "profile_id": PROFILE})
        self.assertEqual(created.status_code, 201)
        body = created.json()
        self.assertEqual(body["title"], "Émission 12")
        self.assertEqual(body["status"], "draft")
        self.assertEqual(self.client.get(f"/api/v1/episodes/{body['id']}").json(), body)
        self.assertEqual([e["id"] for e in self.client.get("/api/v1/episodes").json()], [body["id"]])

    def test_data_persists_across_app_instances(self) -> None:
        episode_id = self.client.post("/api/v1/episodes", json={"title": "A", "profile_id": PROFILE}).json()["id"]
        other = TestClient(create_app(Settings(data_dir=Path(self.tmp.name))))
        self.assertEqual(other.get(f"/api/v1/episodes/{episode_id}").status_code, 200)

    def test_unknown_episode_returns_404(self) -> None:
        response = self.client.get("/api/v1/episodes/inexistant")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "episode_not_found")

    def test_business_validation_returns_400(self) -> None:
        for payload in ({"title": "   ", "profile_id": PROFILE}, {"title": "X", "profile_id": "autre"},
                        {"title": "x" * 121, "profile_id": PROFILE}):
            response = self.client.post("/api/v1/episodes", json=payload)
            self.assertEqual(response.status_code, 400, payload)
            self.assertEqual(response.json()["error"]["code"], "invalid_episode")

    def test_schema_validation_returns_422(self) -> None:
        for payload in ({"title": "X"}, {"title": "X", "profile_id": PROFILE, "extra": 1}):
            self.assertEqual(self.client.post("/api/v1/episodes", json=payload).status_code, 422)

    def test_list_is_empty_initially_and_sorted_recent_first(self) -> None:
        self.assertEqual(self.client.get("/api/v1/episodes").json(), [])
        first = self.client.post("/api/v1/episodes", json={"title": "1", "profile_id": PROFILE}).json()["id"]
        second = self.client.post("/api/v1/episodes", json={"title": "2", "profile_id": PROFILE}).json()["id"]
        self.assertEqual([e["id"] for e in self.client.get("/api/v1/episodes").json()], [second, first])


if __name__ == "__main__":
    unittest.main()
