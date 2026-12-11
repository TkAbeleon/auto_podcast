"""Tests de la configuration et de la limite d'upload (5 Go par défaut)."""

import os
from unittest import mock
import unittest

from autopodcast.config.settings import DEFAULT_MAX_UPLOAD_BYTES, Settings
from autopodcast.infrastructure.storage.upload_policy import (
    DEFAULT_MAX_UPLOAD_BYTES as POLICY_DEFAULT_MAX_UPLOAD_BYTES,
    UploadPolicy,
    format_size_limit,
)

FIVE_GIB = 5 * 1024 * 1024 * 1024


class UploadLimitTests(unittest.TestCase):
    def test_default_limit_is_five_gib(self) -> None:
        self.assertEqual(DEFAULT_MAX_UPLOAD_BYTES, FIVE_GIB)
        self.assertEqual(POLICY_DEFAULT_MAX_UPLOAD_BYTES, FIVE_GIB)
        self.assertEqual(Settings().max_upload_bytes, FIVE_GIB)
        self.assertEqual(UploadPolicy().max_size_bytes, FIVE_GIB)

    def test_from_environment_keeps_default_without_variable(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(Settings.from_environment().max_upload_bytes, FIVE_GIB)

    def test_from_environment_overrides_limit(self) -> None:
        env = {"AUTO_PODCAST_MAX_UPLOAD_BYTES": str(10 * 1024 * 1024 * 1024)}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(
                Settings.from_environment().max_upload_bytes, 10 * 1024 * 1024 * 1024
            )

    def test_from_environment_rejects_invalid_values(self) -> None:
        for raw in ("abc", "0", "-1024"):
            env = {"AUTO_PODCAST_MAX_UPLOAD_BYTES": raw}
            with mock.patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError):
                Settings.from_environment()

    def test_default_host_listens_on_all_interfaces(self) -> None:
        self.assertEqual(Settings().host, "0.0.0.0")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(Settings.from_environment().host, "0.0.0.0")

    def test_host_can_still_be_overridden(self) -> None:
        with mock.patch.dict(os.environ, {"AUTO_PODCAST_HOST": "127.0.0.1"}, clear=True):
            self.assertEqual(Settings.from_environment().host, "127.0.0.1")

    def test_format_size_limit(self) -> None:
        self.assertEqual(format_size_limit(FIVE_GIB), "5,0 Go")
        self.assertEqual(format_size_limit(600 * 1024 * 1024), "600 Mo")
        self.assertEqual(format_size_limit(5000), "5 Ko")
        self.assertEqual(format_size_limit(42), "42 o")


if __name__ == "__main__":
    unittest.main()
