"""Tests des journaux applicatifs (progression des traitements longs)."""

import unittest

from autopodcast.application.tasks import ProgressReporter


class _TaskManagerStub:
    def __init__(self) -> None:
        self.updates = []

    def _update(self, task_id: str, **changes) -> None:
        self.updates.append((task_id, changes))


class ApplicationLoggingTests(unittest.TestCase):
    def test_progress_reporter_logs_stages_and_coarse_progress(self) -> None:
        manager = _TaskManagerStub()
        reporter = ProgressReporter("task-test", manager)

        with self.assertLogs("autopodcast.application.tasks", level="INFO") as captured:
            reporter(0.05, "Segmentation de la voix off")
            reporter(0.15, "Préparation des sources audio")
            reporter(0.16, "Préparation des sources audio")
            reporter(0.40, "Mixage audio")

        messages = "\n".join(captured.output)
        self.assertIn("Segmentation de la voix off", messages)
        self.assertIn("Préparation des sources audio", messages)
        self.assertIn("Mixage audio", messages)
        # Les mises à jour très rapprochées restent visibles dans l'état de tâche,
        # mais ne saturent pas le journal d'une ligne par bloc audio.
        self.assertEqual(len(captured.records), 3)
        self.assertEqual(len(manager.updates), 4)


if __name__ == "__main__":
    unittest.main()
