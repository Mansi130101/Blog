"""Read-only loopback status service. No publishing or browser-control endpoints."""

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import html
import json
from pathlib import Path

from blog_pipeline import ROOT, Pipeline, read_json
from local_worker import runtime_directory
from weekly_worker import weekly_status


def optional_json(path):
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def status(root=ROOT, runtime=None):
    runtime = runtime or runtime_directory()
    journal = optional_json(root / "automation" / "state.json") or {"posts": {}}
    config = optional_json(root / "automation" / "config.json") or {}
    metrics = optional_json(runtime / "engagement.json") if config.get("collect_engagement", True) else None
    try:
        plan = Pipeline(root).plan()
    except Exception as error:
        plan = {"blocked": str(error)}
    return {
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "schedule": "Weekly Saturday 20:00 IST preparation; Medium schedules 14 posts for Sunday–Saturday.",
        "availability": "Host awake and owner logged in for weekly preparation; confirmed Medium schedules do not rely on the host at publication time.",
        "last_run": optional_json(runtime / "last-run.json"), "queue": plan,
        "last_weekly_run": optional_json(runtime / "last-weekly-run.json"),
        "weekly": weekly_status(journal),
        "github_actions": "Green test runs do not confirm scheduling or publication.",
        "analytics": {"available": metrics is not None, "sampled_at": metrics.get("sampled_at") if metrics else None,
                      "stories_measured": len(metrics.get("stories", [])) if metrics else None,
                      "note": "Private metrics remain in local app data, not this endpoint or Git."},
        "posts": [{"title": item["title"], "status": item["status"], "url": item.get("url"),
                   "scheduled_at": item.get("scheduled_at"), "verification_error": item.get("verification_error"),
                   "last_scheduling_error": item.get("last_scheduling_error"),
                   "maintenance_status": item.get("maintenance_status")}
                  for item in journal["posts"].values()],
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in {"/", "/health", "/status"}:
            self.send_error(404)
            return
        if self.path == "/health":
            data = {"ok": True, "service": "blog-automation-status"}
        else:
            data = status()
        text = json.dumps(data, indent=2)
        content_type = "application/json; charset=utf-8"
        if self.path == "/":
            text = ('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="60">'
                    '<title>Blog automation status</title><h1>Blog automation</h1>'
                    '<p>Read-only status. Refreshes every minute. '
                    'Current task enabled/next-run state is available in Windows Task Scheduler.</p><pre>'
                    + html.escape(text) + "</pre>")
            content_type = "text/html; charset=utf-8"
        encoded = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format, *args):
        pass


class StatusHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = False


if __name__ == "__main__":
    port = read_json(ROOT / "automation" / "config.json").get("status_port", 8765)
    StatusHTTPServer(("127.0.0.1", port), Handler).serve_forever()
