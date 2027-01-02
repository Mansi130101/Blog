"""Use the local Edge profile; browser credentials never enter the repository."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


class BrowserFailure(ValueError):
    def __init__(self, message, draft_url=None, candidate_url=None, submission_attempted=None):
        super().__init__(message)
        self.draft_url = draft_url
        self.candidate_url = candidate_url
        self.submission_attempted = submission_attempted


class BrowserMedium:
    def __init__(self, root, config, human_wait_seconds=0):
        self.root, self.config = Path(root), config
        if type(human_wait_seconds) is not int or not 0 <= human_wait_seconds <= 600:
            raise BrowserFailure("Human verification wait must be between 0 and 600 seconds.")
        self.human_wait_seconds = human_wait_seconds

    def request(self, action, **data):
        if sys.platform != "win32" or not os.environ.get("LOCALAPPDATA"):
            raise BrowserFailure("Medium browser publishing requires this signed-in Windows machine.")
        node = shutil.which("node")
        if not node:
            raise BrowserFailure("Node.js is missing; install Node.js 22+.")
        script = self.root / "automation" / "medium_browser_cli.mjs"
        local = Path(os.environ["LOCALAPPDATA"])
        payload = {"action": action, "username": self.config["medium_username"],
                   "profile": str(local / "BlogMediumBrowser"), "root": str(self.root),
                   "headless": False if self.human_wait_seconds else self.config.get("browser_headless", True),
                   "human_wait_seconds": self.human_wait_seconds,
                   "output": str(local / "BlogAutomation" / "runs"), **data}
        try:
            process = subprocess.Popen(
                [node, str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, encoding="utf-8",
            )
            stdout, _ = process.communicate(json.dumps(payload), timeout=300 + self.human_wait_seconds)
        except subprocess.TimeoutExpired:
            if process.poll() is None:
                subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                               capture_output=True, timeout=20, check=False)
            process.communicate(timeout=20)
            raise BrowserFailure("Browser run timed out; inspect the journal and local run artifacts.") from None
        try:
            reply = json.loads(stdout)
        except ValueError:
            raise BrowserFailure("Browser returned no valid result; run npm ci in automation first.") from None
        if process.returncode or not reply.get("ok"):
            raise BrowserFailure(reply.get("error", "Browser publication failed."),
                                 reply.get("draft_url"), reply.get("candidate_url"),
                                 reply.get("submission_attempted"))
        return reply["result"]

    def me(self):
        return self.request("me")

    def stats(self):
        return self.request("stats")

    def publish(self, user_id, payload):
        if user_id != self.config["medium_username"]:
            raise BrowserFailure("Browser account changed after the publication claim.")
        return self.request("publish", idea_id=payload["idea_id"], attempt=payload["attempt"],
                            article=payload)

    def schedule(self, payload):
        return self.request("schedule", idea_id=payload["idea_id"], attempt=payload["attempt"],
                            scheduled_at=payload["scheduled_at"], article=payload)

    def verify_scheduled_publication(self, article):
        return self.request("verify-scheduled", article=article)
