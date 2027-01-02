from datetime import datetime
import json
import unittest
from unittest.mock import Mock
from unittest.mock import patch

from PIL import Image

from blog_pipeline import Blocked, Pipeline
from browser_medium import BrowserFailure, BrowserMedium
import test_blog_pipeline as fixtures
from weekly_worker import IST, prepare_batch, schedule_batch, verify_due, week_slots, weekly_status


class WeeklyBatchTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.PipelineTests("test_complete_mock_flow_and_no_duplicate_on_rerun")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        def render(_spec, path):
            path.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (1, 1)).save(path, format="PNG")
        renderer = patch("blog_pipeline.render_illustration", side_effect=render)
        renderer.start()
        self.addCleanup(renderer.stop)
        (self.root / "BLOG_IDEAS.md").write_text(
            "# Ideas\n## AI\n### Topics and explainers\n"
            + "".join(f"- [ ] **Explanation number {i}** Explain a distinct topic.\n" for i in range(14))
            + "\n### Stories and experiments\n- [ ] **A personal experiment** Real evidence required.\n")
        self.generator = Mock(side_effect=lambda idea, *_: {**self.fixture.draft, "title": idea["title"]})
        self.client = Mock()
        self.client.me.return_value = {"id": "test-author", "username": "test-author"}
        self.client.schedule.side_effect = lambda payload: {
            "scheduling_confirmed": True, "scheduled_at": payload["scheduled_at"],
            "medium_draft_url": f"https://medium.com/p/{self.client.schedule.call_count:x}/edit",
        }
        self.pipeline = Pipeline(self.root, self.generator, self.client)
        self.start = "2030-01-06"
        self.now = datetime(2030, 1, 5, 20, tzinfo=IST)
        self.save = Mock()

    def prepare(self):
        return prepare_batch(self.pipeline, self.start, self.save, self.now)

    def test_prepares_fourteen_distinct_drafts_without_medium_and_resumes(self):
        batch = self.prepare()
        self.assertEqual(len(set(batch["slots"].values())), 14)
        self.assertEqual(list(batch["slots"]), week_slots(self.start))
        self.assertEqual(self.generator.call_count, 14)
        self.client.me.assert_not_called()
        self.client.schedule.assert_not_called()
        self.prepare()
        self.assertEqual(self.generator.call_count, 14)
        self.assertNotIn("a-personal-experiment", batch["slots"].values())

    def test_preparation_failure_resumes_without_regenerating_saved_drafts(self):
        self.generator.side_effect = [
            {**self.fixture.draft, "title": "Explanation number 0"},
            Blocked("Generator unavailable"),
        ]
        with self.assertRaisesRegex(Blocked, "Generator unavailable"):
            self.prepare()
        self.assertEqual(len(self.pipeline.state["weekly_batches"][self.start]["slots"]), 1)
        self.generator.side_effect = lambda idea, *_: {**self.fixture.draft, "title": idea["title"]}
        self.prepare()
        self.assertEqual(self.generator.call_count, 15)

    def test_confirmed_schedules_are_not_published_or_submitted_again(self):
        self.prepare()
        first = schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        self.assertEqual(first["scheduled"], 14)
        self.assertTrue(all(r["status"] == "scheduled" for r in self.pipeline.state["posts"].values()))
        self.assertNotIn("- [x]", (self.root / "BLOG_IDEAS.md").read_text())
        self.assertIsNone(self.pipeline.select())
        second = schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        self.assertEqual(second["status"], "already_scheduled")
        self.assertEqual(self.client.schedule.call_count, 14)
        self.client.publish.assert_not_called()

    def test_access_challenge_prevents_all_claims_and_clicks(self):
        self.prepare()
        self.client.me.side_effect = Blocked("Cloudflare human challenge")
        with self.assertRaisesRegex(Blocked, "Cloudflare"):
            schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        self.assertTrue(all(r["status"] == "ready" for r in self.pipeline.state["posts"].values()))
        self.client.schedule.assert_not_called()

    def test_claim_push_failure_prevents_scheduling_and_blocks_restart(self):
        self.prepare()
        with self.assertRaisesRegex(Blocked, "Push rejected"):
            schedule_batch(self.pipeline, self.start, Mock(side_effect=Blocked("Push rejected")),
                           Mock(), self.now)
        self.client.schedule.assert_not_called()
        with self.assertRaisesRegex(Blocked, "uncertain"):
            schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)

    def test_lost_schedule_confirmation_requires_reconciliation(self):
        self.prepare()
        self.client.schedule.side_effect = TimeoutError("Response lost")
        with self.assertRaises(TimeoutError):
            schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        self.assertIn("needs_reconciliation",
                      [r["status"] for r in self.pipeline.state["posts"].values()])
        with self.assertRaisesRegex(Blocked, "uncertain"):
            schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        self.assertEqual(self.client.schedule.call_count, 1)

    def test_proven_preclick_challenge_preserves_ready_draft_without_retrying(self):
        self.prepare()
        self.client.schedule.side_effect = BrowserFailure("Cloudflare human challenge",
                                                         submission_attempted=False)
        with self.assertRaisesRegex(BrowserFailure, "Cloudflare"):
            schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        self.assertTrue(all(r["status"] == "ready" for r in self.pipeline.state["posts"].values()))
        self.assertEqual(self.client.schedule.call_count, 1)
        record = next(iter(self.pipeline.state["posts"].values()))
        self.assertIn("last_scheduling_failure", record)
        self.assertNotIn("attempt", record)

    def test_browser_reply_proof_controls_safe_ready_vs_ambiguous_recovery(self):
        self.prepare()
        browser = BrowserMedium(self.root, self.pipeline.config, human_wait_seconds=600)
        process = Mock(returncode=1)
        self.client.schedule.side_effect = browser.schedule
        with patch("browser_medium.sys.platform", "win32"), \
                patch.dict("os.environ", {"LOCALAPPDATA": str(self.root)}), \
                patch("browser_medium.shutil.which", return_value="node"), \
                patch("browser_medium.subprocess.Popen", return_value=process):
            for attempted, expected in [(False, "ready"), (True, "needs_reconciliation")]:
                process.communicate.return_value = (json.dumps({
                    "ok": False, "error": "Challenge or lost response",
                    "submission_attempted": attempted,
                }), "")
                with self.assertRaises(BrowserFailure):
                    schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
                self.assertEqual(next(iter(self.pipeline.state["posts"].values()))["status"], expected)
        self.assertEqual(self.client.schedule.call_count, 2)
        self.assertEqual(process.communicate.call_args.kwargs["timeout"], 900)
        payload = json.loads(process.communicate.call_args.args[0])
        self.assertEqual(payload["human_wait_seconds"], 600)
        self.assertFalse(payload["headless"])

    def test_wrong_schedule_confirmation_requires_reconciliation(self):
        self.prepare()
        self.client.schedule.side_effect = None
        self.client.schedule.return_value = {
            "scheduling_confirmed": True, "scheduled_at": "2030-01-07T09:00:00+05:30",
            "medium_draft_url": "https://medium.com/p/abc123/edit",
        }
        with self.assertRaisesRegex(Blocked, "verify"):
            schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        self.assertIn("needs_reconciliation",
                      [r["status"] for r in self.pipeline.state["posts"].values()])

    def test_expired_slot_is_not_shifted_or_published_as_catchup(self):
        self.prepare()
        with self.assertRaisesRegex(Blocked, "expired"):
            schedule_batch(self.pipeline, self.start, self.save, Mock(),
                           datetime(2030, 1, 6, 10, tzinfo=IST))
        self.client.schedule.assert_not_called()

    def test_overlapping_week_is_rejected_without_creating_more_drafts(self):
        self.prepare()
        with self.assertRaisesRegex(Blocked, "overlaps"):
            prepare_batch(self.pipeline, "2030-01-07", self.save, self.now)
        self.assertEqual(self.generator.call_count, 14)

    def test_due_verification_is_read_only_and_unavailable_is_not_failure(self):
        self.prepare()
        schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        self.client.verify_scheduled_publication.side_effect = Blocked("Network unavailable")
        due = datetime(2030, 1, 6, 9, 15, tzinfo=IST)
        result = verify_due(self.pipeline, self.save, due)
        self.assertEqual(len(result["unavailable"]), 1)
        self.assertEqual(self.client.schedule.call_count, 14)
        self.assertTrue(all(r["status"] == "scheduled" for r in self.pipeline.state["posts"].values()))
        self.client.verify_scheduled_publication.side_effect = None
        self.client.verify_scheduled_publication.return_value = {
            "id": "1", "url": "https://medium.com/@test-author/story-1", "anonymous_verified": True,
        }
        verified = verify_due(self.pipeline, self.save, due)
        self.assertEqual(len(verified["published"]), 1)
        self.assertIn("- [x]", (self.root / "BLOG_IDEAS.md").read_text())
        self.client.publish.assert_not_called()

    def test_dashboard_distinguishes_prepared_scheduled_and_overdue(self):
        self.prepare()
        prepared = weekly_status(self.pipeline.state, self.now)
        self.assertEqual(prepared["confirmed_future_posts"], 0)
        self.assertEqual(len(prepared["unscheduled_future_slots"]), 14)
        schedule_batch(self.pipeline, self.start, self.save, Mock(), self.now)
        scheduled = weekly_status(self.pipeline.state, self.now)
        self.assertEqual(scheduled["coverage_days_at_two_posts_daily"], 7)
        due = datetime(2030, 1, 6, 9, 15, tzinfo=IST)
        self.assertEqual(len(weekly_status(self.pipeline.state, due)["overdue_unverified_titles"]), 1)
