import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from blog_pipeline import Blocked
from browser_medium import BrowserFailure
from local_worker import TransientFetchFailure, retryable_before_publication, sync_checkout
from scheduled_runner import run


class ScheduledRetryTests(unittest.TestCase):
    def test_network_failure_is_spaced_then_stops_on_success(self):
        retry = json.dumps({"status": "blocked", "retryable_prepublication": True})
        success = json.dumps({"status": "success", "result": {"status": "published"}})
        worker = Mock(side_effect=[(1, retry), (1, retry), (0, success)])
        sleep = Mock()
        self.assertEqual(run(worker, sleep, delay_seconds=120), 0)
        self.assertEqual(worker.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(sleep.call_args_list, [call(120), call(240)])

    def test_retries_are_bounded(self):
        worker = Mock(return_value=(1, '{"retryable_prepublication": true}'))
        sleep = Mock()
        self.assertEqual(run(worker, sleep, max_retries=3), 1)
        self.assertEqual(worker.call_count, 4)
        self.assertEqual(sleep.call_count, 3)
        self.assertEqual(sleep.call_args_list, [call(180), call(360), call(480)])

    def test_backoff_respects_maximum_delay(self):
        worker = Mock(return_value=(1, '{"retryable_prepublication": true}'))
        sleep = Mock()
        self.assertEqual(run(worker, sleep, max_retries=4, delay_seconds=120, max_delay_seconds=300), 1)
        self.assertEqual(sleep.call_args_list, [call(120), call(240), call(300), call(300)])

    def test_challenge_uncertain_result_and_bad_output_never_retry(self):
        for output in ('{"status":"blocked","error":"Attention Required! | Cloudflare"}',
                       '{"status":"blocked","error":"needs_reconciliation"}',
                       '{"retryable_prepublication":"true"}', 'not json'):
            with self.subTest(output=output):
                worker, sleep = Mock(return_value=(1, output)), Mock()
                self.assertEqual(run(worker, sleep), 1)
                self.assertEqual(worker.call_count, 1)
                sleep.assert_not_called()

    def test_only_fetch_connectivity_failures_are_retryable(self):
        calls = ["main", "", "abc"]
        network = subprocess.CalledProcessError(1, "git", stderr="Could not resolve host: example")
        with patch("local_worker.git", side_effect=[*calls, network]):
            with self.assertRaises(TransientFetchFailure):
                sync_checkout("unused")
        auth = subprocess.CalledProcessError(1, "git", stderr="Authentication failed")
        with patch("local_worker.git", side_effect=[*calls, auth]):
            with self.assertRaises(subprocess.CalledProcessError):
                sync_checkout("unused")
        with patch("local_worker.git", side_effect=["main", " M file"]):
            with self.assertRaises(Blocked):
                sync_checkout("unused")

    def test_browser_network_errors_require_clean_non_uncertain_journal(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "automation").mkdir()
            path = root / "automation" / "state.json"
            failure = BrowserFailure("net::ERR_CONNECTION_RESET")
            for state, clean, expected in (("ready", "", True), ("publishing", "", False),
                                            ("needs_reconciliation", "", False),
                                            ("ready", " M state", False)):
                path.write_text(json.dumps({"posts": {"id": {"status": state}}}))
                with patch("local_worker.git", return_value=clean):
                    self.assertEqual(retryable_before_publication(failure, root), expected)
            challenge = BrowserFailure("net::ERR_CONNECTION_RESET Attention Required! | Cloudflare")
            self.assertFalse(retryable_before_publication(challenge, root))
