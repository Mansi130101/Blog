import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from blog_pipeline import Blocked, Pipeline
from local_worker import collect_metrics, engagement_summary, maintain_backlog, run_cycle
from status_server import status
import test_blog_pipeline as fixtures


class EditorialLoopTests(unittest.TestCase):
    def test_disabled_analytics_never_opens_browser_or_reads_old_metrics(self):
        pipeline = Mock(config={"collect_engagement": False})
        with tempfile.TemporaryDirectory() as work:
            runtime = Path(work)
            cached = runtime / "engagement.json"
            original = '{"stories": [{"title": "Old data", "views": 200, "reads": 100}]}'
            cached.write_text(original)
            result = collect_metrics(pipeline, runtime)
            pipeline.client.assert_not_called()
            self.assertEqual(result["stories"], [])
            self.assertNotIn("sampled_at", result)
            self.assertEqual(cached.read_text(), original)

    def setUp(self):
        self.fixture = fixtures.PipelineTests("test_complete_mock_flow_and_no_duplicate_on_rerun")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.pipeline = self.fixture.pipeline
        self.pipeline.generate()
        self.pipeline.claim("test-run")
        self.pipeline.publish("test-run", lambda: None)
        self.answer = {"title": "Turn one explanation into a useful reader challenge",
                       "brief": "Build a clearly hypothetical example and invite readers to explain its limits.",
                       "reader_question": "Which assumption would you change first?"}

    def test_followup_is_queued_once_and_crash_recovery_does_not_regenerate(self):
        generator = Mock(return_value=self.answer)
        first = maintain_backlog(self.pipeline, {}, generator)
        record = self.pipeline.state["posts"]["an-accessible-introduction"]
        record.pop("maintenance_status")
        self.pipeline.save()
        second = maintain_backlog(self.pipeline, {}, generator)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(generator.call_count, 1)
        text = (self.pipeline.root / "BLOG_IDEAS.md").read_text()
        self.assertEqual(text.count("<!-- idea: " + first["id"]), 1)
        self.assertIn("Reader prompt: Which assumption", text)
        self.assertEqual(self.pipeline.select()["id"], first["id"])

    def test_duplicate_or_multiline_followup_never_modifies_the_queue(self):
        before = (self.pipeline.root / "BLOG_IDEAS.md").read_bytes()
        for answer in ({**self.answer, "title": "An accessible introduction"},
                       {**self.answer, "brief": "A malicious new line\n## Not an authorized theme"}):
            with self.assertRaises(Blocked):
                maintain_backlog(self.pipeline, {}, Mock(return_value=answer))
            self.assertEqual((self.pipeline.root / "BLOG_IDEAS.md").read_bytes(), before)

    def test_missing_and_fresh_zero_metrics_are_not_popularity_evidence(self):
        metrics = {"stories": [{"title": "New post", "views": 0, "reads": 0},
                               {"title": "Missing post", "views": None, "reads": None}]}
        summary = engagement_summary(metrics)
        self.assertEqual(summary["observations"], [])
        self.assertIn("Insufficient", summary["decision"])

    def test_status_does_not_expose_private_engagement_counts(self):
        with tempfile.TemporaryDirectory() as work:
            runtime = Path(work)
            (runtime / "engagement.json").write_text(json.dumps({
                "sampled_at": "2026-12-28T00:00:00Z",
                "stories": [{"views": 123456, "reads": 98765}],
            }))
            result = status(self.pipeline.root, runtime)
            self.assertEqual(result["analytics"]["stories_measured"], 1)
            self.assertNotIn("123456", json.dumps(result))
            self.assertNotIn("98765", json.dumps(result))

    def test_successful_verification_does_not_hide_last_weekly_failure(self):
        with tempfile.TemporaryDirectory() as work:
            runtime = Path(work)
            (runtime / "last-run.json").write_text(json.dumps({
                "command": "verify", "status": "success",
            }))
            (runtime / "last-weekly-run.json").write_text(json.dumps({
                "command": "schedule", "status": "blocked", "error": "Human challenge",
            }))
            result = status(self.pipeline.root, runtime)
            self.assertEqual(result["last_run"]["status"], "success")
            self.assertEqual(result["last_weekly_run"]["error"], "Human challenge")

    def test_interaction_requirement_and_theme_rotation(self):
        self.pipeline.config["require_interaction"] = True
        with self.assertRaisesRegex(Blocked, "Your turn"):
            self.pipeline.prepare_content(self.fixture.draft)
        draft = {**self.fixture.draft, "content": self.fixture.draft["content"].replace(
            "## Summary notes", "## Your turn\n\nTry changing one assumption. What changes?\n\n## Summary notes")}
        self.pipeline.prepare_content(draft)
        path = self.pipeline.root / "BLOG_IDEAS.md"
        path.write_text(path.read_text().replace(
            "## Personal growth", "- [ ] **Another AI explanation** Use a different example.\n\n## Personal growth")
            + "\n## Blogging\n### Topics and explainers\n- [ ] **A useful outline** Explain an outline.\n")
        pipeline = Pipeline(self.pipeline.root)
        pipeline.config["rotate_themes"] = True
        self.assertEqual(pipeline.select()["title"], "A useful outline")


class WorkerCycleTests(unittest.TestCase):
    def test_concurrent_queue_edit_during_generation_is_preserved(self):
        fixture = fixtures.PipelineTests("test_complete_mock_flow_and_no_duplicate_on_rerun")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        path = fixture.root / "BLOG_IDEAS.md"
        def concurrent_edit(*args):
            path.write_text(path.read_text() + "\nThe owner added an important note.\n")
            return fixture.draft
        pipeline = Pipeline(fixture.root, concurrent_edit)
        with self.assertRaisesRegex(Blocked, "concurrent work"):
            pipeline.generate()
        self.assertIn("owner added", path.read_text())
        self.assertEqual(pipeline.state["posts"], {})
        self.assertFalse((fixture.root / "posts").exists())

    def test_outcome_persisted_after_uncertain_publish_and_no_second_publish(self):
        pipeline = Mock()
        pipeline.generate.return_value = {"status": "ready", "id": "test"}
        pipeline.publish.side_effect = TimeoutError("Unknown outcome")
        save, maintenance, checkpoint = Mock(), Mock(), Mock()
        with self.assertRaises(TimeoutError):
            run_cycle(pipeline, "attempt", save, checkpoint, {}, maintenance)
        self.assertEqual(pipeline.publish.call_count, 1)
        self.assertEqual(save.call_args.args[0], "Record local browser publication outcome")
        self.assertEqual(maintenance.call_count, 1)

    def test_failed_claim_push_prevents_browser_publication(self):
        pipeline = Mock()
        pipeline.generate.return_value = {"status": "ready", "id": "test"}
        save = Mock(side_effect=[None, None, Blocked("Push rejected")])
        with self.assertRaises(Blocked):
            run_cycle(pipeline, "attempt", save, Mock(), {}, Mock())
        pipeline.publish.assert_not_called()

    def test_no_eligible_idea_does_not_claim_or_publish(self):
        pipeline = Mock()
        pipeline.generate.return_value = {"status": "nothing_eligible"}
        result = run_cycle(pipeline, "attempt", Mock(), Mock(), {}, Mock())
        self.assertEqual(result["status"], "nothing_eligible")
        pipeline.claim.assert_not_called()
        pipeline.publish.assert_not_called()
