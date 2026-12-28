import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from blog_pipeline import (
    Blocked, Pipeline, execution_lock, generate_with_copilot, load_ideas, write_json,
)


class FakeMedium:
    def __init__(self):
        self.username = "test-author"
        self.calls = []
        self.fail_after_creation = False

    def me(self):
        return {"id": "test-user", "username": self.username}

    def publish(self, user_id, payload):
        self.calls.append((user_id, payload))
        if self.fail_after_creation:
            raise TimeoutError("Response lost after creation")
        return {"id": "test-post", "url": "https://medium.com/@test-author/test-post",
                "publishStatus": "public"}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        (self.root / "automation").mkdir()
        (self.root / "BLOG_IDEAS.md").write_text(
            "# Ideas\n\n## AI\n### Topics and explainers\n"
            "- [ ] **An accessible introduction** Explain one idea.\n\n"
            "## Personal growth\n### Stories and experiments\n"
            "- [ ] **A personal experiment** Report real results.\n",
            encoding="utf-8",
        )
        self.config = {
            "medium_username": "test-author", "allow_unsupported_medium_api": True,
            "allow_unreviewed_ai_publication": True, "minimum_words": 20,
            "maximum_words": 200, "generation_timeout_seconds": 30,
            "disclosure": "This article was generated with AI assistance.",
            "footer": "AI-generated content.", "reference_urls": ["https://example.com/source"],
        }
        write_json(self.root / "automation" / "config.json", self.config)
        write_json(self.root / "automation" / "state.json", {"version": 1, "posts": {}})
        self.draft = {"title": "An accessible introduction",
                      "content": ("## The situation\n\nAn ordinary question needs a clear explanation.\n\n"
                                  "<!-- illustration -->\n\n## A clear example\n\n"
                                  + "An illustrative example has useful limitations. " * 8
                                  + "\n\n## Summary notes\n\n- Start with a question.\n"
                                  "- Follow one example.\n- Recognize its limitations.\n"),
                      "tags": ["Learning"],
                      "illustration": {
                          "title": "A useful explanation",
                          "alt": "Question, example, and takeaway connected in sequence",
                          "caption": "An illustrative route from question to takeaway.",
                          "steps": [
                              {"label": "Question", "detail": "Identify what needs explaining."},
                              {"label": "Example", "detail": "Follow a concrete situation."},
                              {"label": "Takeaway", "detail": "Understand the result and limitations."},
                          ],
                      }}
        self.client = FakeMedium()
        self.generated = []

        def generate(idea, evidence, config):
            self.generated.append(idea["id"])
            return dict(self.draft)

        self.generator = generate
        self.pipeline = self.reload()

    def reload(self):
        return Pipeline(self.root, self.generator, self.client)

    def test_complete_mock_flow_and_no_duplicate_on_rerun(self):
        prepared = self.pipeline.generate()
        self.pipeline = self.reload()
        claimed = self.pipeline.claim("run-1")

        def checkpoint():
            saved = json.loads((self.root / "automation" / "state.json").read_text())
            self.assertEqual(saved["posts"][claimed["id"]]["status"], "publishing")
            self.assertEqual(len(self.client.calls), 0)

        result = self.pipeline.publish("run-1", checkpoint)
        self.assertEqual(result["status"], "published")
        self.assertEqual(len(self.client.calls), 1)
        payload = self.client.calls[0][1]
        self.assertEqual(payload["publishStatus"], "public")
        self.assertFalse(payload["notifyFollowers"])
        self.assertNotIn(self.config["disclosure"], payload["content"])
        self.assertTrue(payload["content"].endswith("*AI-generated content.*\n"))
        self.assertIn("![Question, example, and takeaway", payload["content"])
        self.assertIn("*AI-assisted illustration:", payload["content"])
        self.assertTrue(self.pipeline.illustration_path(prepared["id"]).is_file())
        self.assertIn("- [x] **[An accessible introduction]", (self.root / "BLOG_IDEAS.md").read_text())
        self.assertEqual(self.reload().generate()["status"], "nothing_eligible")
        self.assertEqual(self.generated, [prepared["id"]])

    def test_uncertain_post_is_never_retried(self):
        self.pipeline.generate()
        self.pipeline.claim("run-1")
        self.client.fail_after_creation = True
        with self.assertRaises(TimeoutError):
            self.pipeline.publish("run-1", lambda: None)
        with self.assertRaises(Blocked):
            self.reload().generate()
        with self.assertRaises(Blocked):
            self.reload().publish("run-1", lambda: None)
        self.assertEqual(len(self.client.calls), 1)

    def test_crash_after_claim_blocks_future_run(self):
        self.pipeline.generate()
        self.pipeline.claim("run-1")
        with self.assertRaises(Blocked):
            self.reload().claim("run-2")
        self.assertEqual(self.client.calls, [])

    def test_missing_remote_checkpoint_prevents_post(self):
        self.pipeline.generate()
        self.pipeline.claim("run-1")
        with self.assertRaises(Blocked):
            self.pipeline.publish("run-1", lambda: (_ for _ in ()).throw(Blocked("Not pushed")))
        self.assertEqual(self.client.calls, [])

    def test_wrong_account_prevents_claim(self):
        self.pipeline.generate()
        self.client.username = "another-account"
        with self.assertRaises(Blocked):
            self.pipeline.claim("run-1")
        self.assertEqual(self.client.calls, [])

    def test_account_changed_after_claim_prevents_post(self):
        self.pipeline.generate()
        self.pipeline.claim("run-1")
        self.client.username = "another-account"
        with self.assertRaises(Blocked):
            self.pipeline.publish("run-1", lambda: None)
        self.assertEqual(self.client.calls, [])
        record = self.reload().state["posts"]["an-accessible-introduction"]
        self.assertEqual(record["status"], "ready")
        self.assertEqual(record["last_prepublication_failure"], "run-1")

    def test_prepublication_failure_returns_to_ready_without_a_publish_call(self):
        self.pipeline.generate()
        self.pipeline.claim("run-1")
        with patch.object(self.pipeline, "publishing_preflight",
                          side_effect=ValueError("Cloudflare challenge")):
            with self.assertRaises(ValueError):
                self.pipeline.publish("run-1", lambda: None)
        record = self.reload().state["posts"]["an-accessible-introduction"]
        self.assertEqual(record["status"], "ready")
        self.assertEqual(record["last_prepublication_failure"], "run-1")
        self.assertEqual(self.client.calls, [])

    def test_opt_ins_are_required(self):
        for field in ("allow_unsupported_medium_api", "allow_unreviewed_ai_publication"):
            with self.subTest(field=field):
                self.pipeline.config[field] = False
                with self.assertRaises(Blocked):
                    self.pipeline.publishing_preflight()
                self.pipeline.config[field] = True

    def test_no_medium_credential_blocks_preflight(self):
        self.pipeline.medium = None
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(Blocked):
                self.pipeline.publishing_preflight()

    def test_story_waits_for_evidence(self):
        first = self.pipeline.generate()
        self.pipeline.state["posts"][first["id"]]["status"] = "published"
        self.pipeline.save()
        self.assertIsNone(self.reload().select())
        evidence = self.root / "automation" / "evidence" / "a-personal-experiment.md"
        evidence.parent.mkdir()
        evidence.write_text("Author-supplied observations; do not invent missing measurements.")
        self.assertEqual(self.reload().select()["id"], "a-personal-experiment")

    def test_ready_draft_is_reused_and_id_survives_title_edit(self):
        first = self.pipeline.generate()
        backlog = self.root / "BLOG_IDEAS.md"
        backlog.write_text(backlog.read_text().replace("**An accessible introduction**", "**A clearer title**"))
        again = self.reload().generate()
        self.assertEqual(again["id"], first["id"])
        self.assertTrue(again["reused"])
        self.assertEqual(len(self.generated), 1)

    def test_duplicate_ids_rejected(self):
        backlog = self.root / "BLOG_IDEAS.md"
        backlog.write_text(backlog.read_text() + "- [ ] **An accessible introduction** Duplicate.\n")
        with self.assertRaises(Blocked):
            load_ideas(self.root)

    def test_invalid_generated_content_rejected(self):
        for changes in ({"content": "Too short"}, {"tags": ["x"] * 6},
                        {"content": self.draft["content"] + "\nhttps://unapproved.example/"},
                        {"content": self.draft["content"] + "<script>alert(1)</script>"}):
            with self.subTest(changes=changes):
                with self.assertRaises(Blocked):
                    self.pipeline.prepare_content({**self.draft, **changes})

    def test_off_topic_title_is_rejected_without_persisting_a_draft(self):
        self.pipeline.generator = lambda *args: {**self.draft, "title": "An unrelated topic"}
        with self.assertRaises(Blocked):
            self.pipeline.generate()
        self.assertEqual(self.reload().state["posts"], {})
        self.assertFalse((self.root / "posts").exists())

    def test_missing_visual_or_summary_is_rejected(self):
        for content in (
            self.draft["content"].replace("<!-- illustration -->", ""),
            self.draft["content"].replace("## Summary notes", "## Conclusion"),
            self.draft["content"].replace("- Follow one example.\n", ""),
        ):
            with self.subTest(content=content):
                with self.assertRaises(Blocked):
                    self.pipeline.prepare_content({**self.draft, "content": content})

    def test_missing_or_unrenderable_visual_spec_does_not_save_a_draft(self):
        for spec in (None, {**self.draft["illustration"], "steps": []},
                     {**self.draft["illustration"], "title": "W" * 70}):
            with self.subTest(spec=spec):
                self.pipeline.generator = lambda *args: {**self.draft, "illustration": spec}
                with self.assertRaises(Blocked):
                    self.pipeline.generate()
                self.assertEqual(self.reload().state["posts"], {})
                self.assertFalse(self.pipeline.draft_path("an-accessible-introduction").exists())

    def test_missing_illustration_file_blocks_claim_before_publication(self):
        generated = self.pipeline.generate()
        self.pipeline.illustration_path(generated["id"]).unlink()
        with self.assertRaises(Blocked):
            self.pipeline.claim("run-1")
        self.assertEqual(self.reload().state["posts"][generated["id"]]["status"], "ready")
        self.assertEqual(self.client.calls, [])

    def test_cached_draft_must_still_have_summary_notes_and_only_its_own_image(self):
        generated = self.pipeline.generate()
        path = self.pipeline.draft_path(generated["id"])
        original = path.read_text(encoding="utf-8")
        for content in (
            original.replace("## Summary notes", "## Conclusion"),
            original.replace("## Summary notes", "![extra](https://example.com)\n\n## Summary notes"),
        ):
            with self.subTest(content=content):
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(Blocked):
                    self.pipeline.generate()

    def test_removed_footer_prevents_post(self):
        generated = self.pipeline.generate()
        self.pipeline.claim("run-1")
        path = self.pipeline.draft_path(generated["id"])
        path.write_text(path.read_text().replace(self.config["footer"], ""))
        with self.assertRaises(Blocked):
            self.pipeline.publish("run-1", lambda: None)
        self.assertEqual(self.client.calls, [])

    def test_ai_note_cannot_be_added_to_the_opening_or_twice(self):
        for note in (self.config["disclosure"], self.config["footer"]):
            with self.subTest(note=note):
                with self.assertRaises(Blocked):
                    self.pipeline.prepare_content({**self.draft, "content": note + "\n\n" + self.draft["content"]})

    def test_browser_opt_in_does_not_enable_unsupported_api(self):
        self.pipeline.config.update(publisher="browser", allow_browser_publication=True,
                                    allow_unsupported_medium_api=False)
        self.assertEqual(self.pipeline.publishing_preflight(), "test-user")
        self.pipeline.config["allow_browser_publication"] = False
        with self.assertRaises(Blocked):
            self.pipeline.publishing_preflight()

    def test_edited_ready_draft_is_revalidated_before_publication(self):
        generated = self.pipeline.generate()
        self.pipeline.claim("run-1")
        path = self.pipeline.draft_path(generated["id"])
        path.write_text(path.read_text().replace("## A clear example", "https://unapproved.example/"))
        with self.assertRaises(Blocked):
            self.pipeline.publish("run-1", lambda: None)
        self.assertEqual(self.client.calls, [])

    def test_local_execution_lock_rejects_concurrent_run_and_releases(self):
        (self.root / ".git").mkdir()
        with patch("blog_pipeline.subprocess.check_output", return_value=".git/blog-automation.lock\n"):
            with execution_lock(self.root):
                with self.assertRaises(Blocked):
                    with execution_lock(self.root):
                        self.fail("Concurrent execution was allowed")
            with execution_lock(self.root):
                pass

    def test_generator_has_no_publishing_credentials_or_tools(self):
        completed = type("Result", (), {"returncode": 0, "stdout": json.dumps(self.draft)})()
        with patch.dict(os.environ, {"MEDIUM_TOKEN": "test-only", "GITHUB_TOKEN": "test-only"}):
            with patch("blog_pipeline.shutil.which", return_value="copilot"):
                with patch("blog_pipeline.subprocess.run", return_value=completed) as run:
                    generate_with_copilot(self.pipeline.ideas[0], "", self.config)
        args, kwargs = run.call_args
        self.assertIn("--available-tools", args[0])
        self.assertEqual(args[0][args[0].index("--available-tools") + 1], "--no-custom-instructions")
        self.assertNotIn("MEDIUM_TOKEN", kwargs["env"])
        self.assertNotIn("GITHUB_TOKEN", kwargs["env"])
        self.assertNotEqual(Path(kwargs["cwd"]), self.root)
        self.assertFalse(kwargs["shell"])
        self.assertIn("An accessible introduction", kwargs["input"])
        self.assertIn("Hindu/Sanatan scripture or katha", kwargs["input"])
        self.assertIn("Bhagavad", kwargs["input"])
        self.assertNotIn(kwargs["input"], args[0])

    def test_published_links_and_plain_publication_checklist_are_parsed_correctly(self):
        backlog = self.root / "BLOG_IDEAS.md"
        backlog.write_text(
            "# Ideas\n## AI\n### Topics\n"
            "- [x] **[Published title](https://medium.com/@author/post)** "
            "<!-- idea: original-id -->\n"
            "## Before publishing\n- [ ] Verify factual claims.\n"
        )
        ideas = load_ideas(self.root)
        self.assertEqual([(i["id"], i["title"], i["done"]) for i in ideas],
                         [("original-id", "Published title", True)])


if __name__ == "__main__":
    unittest.main()
