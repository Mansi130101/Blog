"""Prepare a durable seven-day batch, schedule it on Medium, and verify without posting."""

import argparse
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

from blog_pipeline import (
    ROOT, Blocked, Pipeline, UNCERTAIN, execution_lock, read_json, remote_checkpoint, write_json,
)
from local_worker import (
    maintain_backlog, persist, retryable_before_publication, runtime_directory, sync_checkout,
)

IST = timezone(timedelta(hours=5, minutes=30))
TIMES = ("09:00", "18:00")


def now_ist():
    return datetime.now(IST)


def week_slots(start):
    start = date.fromisoformat(start)
    return [(datetime.combine(start + timedelta(days=day), time.fromisoformat(hour), IST)).isoformat()
            for day in range(7) for hour in TIMES]


def prepare_batch(pipeline, start, save, now=None):
    now = now or now_ist()
    slots = week_slots(start)
    if (start not in pipeline.state.get("weekly_batches", {})
            and datetime.fromisoformat(slots[0]) <= now + timedelta(minutes=15)):
        raise Blocked("A new batch must begin at least 15 minutes in the future.")
    batches = pipeline.state.setdefault("weekly_batches", {})
    if any(key != start and set(entry["slots"]) & set(slots) for key, entry in batches.items()):
        raise Blocked("The requested week overlaps an existing batch; resume its original start date.")
    batch = batches.setdefault(start, {"slots": {}, "created_at": now.isoformat()})
    for record in pipeline.state["posts"].values():
        if record["status"] in UNCERTAIN:
            raise Blocked("Reconcile the uncertain attempt before preparing or scheduling another batch.")
    assigned = {idea_id for entry in batches.values() for idea_id in entry["slots"].values()}
    for slot in slots:
        if slot in batch["slots"]:
            record = pipeline.state["posts"].get(batch["slots"][slot])
            if not record or record.get("scheduled_at") != slot:
                raise Blocked("Batch assignment and publication journal disagree.")
            continue
        prepared = pipeline.generate(exclude=assigned)
        if prepared["status"] == "nothing_eligible":
            raise Blocked("Not enough evidence-eligible topics to fill the seven-day batch.")
        idea_id = prepared["id"]
        record = pipeline.state["posts"][idea_id]
        if record.get("scheduled_at"):
            raise Blocked("An existing draft already belongs to another slot.")
        record["scheduled_at"] = slot
        record["batch_start"] = start
        batch["slots"][slot] = idea_id
        assigned.add(idea_id)
        pipeline.save()
        save("Prepare weekly blog draft and slot")
    batch["prepared_at"] = now_ist().isoformat()
    pipeline.save()
    save("Record complete seven-day blog preparation")
    return batch


def article_payload(pipeline, idea_id):
    record = pipeline.state["posts"][idea_id]
    return {
        "title": record["title"], "content": pipeline.validate_ready(idea_id, record),
        "tags": record["tags"], "illustration": record["illustration"],
        "imagePath": str(pipeline.illustration_path(idea_id)),
        "imageUrl": f"https://raw.githubusercontent.com/Mansi130101/Blog/main/posts/illustrations/{idea_id}.png",
        "footer": pipeline.config["footer"], "draftUrl": record.get("medium_draft_url"),
    }


def schedule_batch(pipeline, start, save, checkpoint, now=None):
    batch = pipeline.state.get("weekly_batches", {}).get(start)
    if not batch or set(batch["slots"]) != set(week_slots(start)):
        raise Blocked("Prepare and persist all 14 slots before scheduling.")
    for record in pipeline.state["posts"].values():
        if record["status"] in UNCERTAIN:
            raise Blocked("An uncertain attempt needs reconciliation; no schedule click will be retried.")
    pending = [(slot, idea_id) for slot, idea_id in sorted(batch["slots"].items())
               if pipeline.state["posts"][idea_id]["status"] not in {"scheduled", "published"}]
    if not pending:
        return {"status": "already_scheduled", "batch_start": start, "scheduled": 14}
    # Check access before creating any scheduling claim. Analytics remain disabled.
    user_id = pipeline.publishing_preflight()
    for slot, idea_id in pending:
        if datetime.fromisoformat(slot) <= (now or now_ist()) + timedelta(minutes=15):
            raise Blocked("A batch slot has expired; do not catch up or silently move its date.")
        record = pipeline.state["posts"][idea_id]
        if record["status"] != "ready" or record.get("scheduled_at") != slot:
            raise Blocked("The draft is not ready for its assigned slot.")
        payload = article_payload(pipeline, idea_id)
        attempt = "weekly-" + uuid.uuid4().hex
        record.update(status="scheduling", attempt=attempt, medium_user_id=user_id,
                      publishing_method="browser-schedule")
        pipeline.save()
        # A failed claim push must prevent contacting the scheduling endpoint.
        save("Journal weekly Medium scheduling attempt")
        checkpoint()
        try:
            result = pipeline.client().schedule({
                **payload, "idea_id": idea_id, "attempt": attempt, "scheduled_at": slot,
            })
            draft_url = result.get("medium_draft_url", "")
            if (result.get("scheduling_confirmed") is not True
                    or result.get("scheduled_at") != slot
                    or not re.fullmatch(
                        r"https://medium\.com/p/[a-f0-9]+/edit", draft_url)
                    or any(key != idea_id and item.get("medium_draft_url") == draft_url
                           for key, item in pipeline.state["posts"].items())):
                raise Blocked("Medium did not verify the assigned schedule.")
            record.update(status="scheduled", medium_draft_url=draft_url,
                          schedule_confirmed_at=now_ist().isoformat())
        except Exception as error:
            if getattr(error, "submission_attempted", None) is False:
                record.update(status="ready", last_scheduling_failure=attempt,
                              last_scheduling_error=str(error))
                for key in ("attempt", "medium_user_id", "publishing_method"):
                    record.pop(key, None)
            else:
                record["status"] = "needs_reconciliation"
            draft_url = getattr(error, "draft_url", None)
            if draft_url and re.fullmatch(r"https://medium\.com/p/[a-f0-9]+/edit", draft_url):
                record["medium_draft_url"] = draft_url
            raise
        finally:
            pipeline.save()
            save("Record weekly Medium scheduling outcome")
    batch["scheduled_at"] = now_ist().isoformat()
    pipeline.save()
    save("Record complete Medium weekly schedule")
    return {"status": "scheduled", "batch_start": start, "scheduled": len(batch["slots"])}


def verify_due(pipeline, save, now=None):
    now = now or now_ist()
    verified, unavailable = [], []
    for idea_id, record in list(pipeline.state["posts"].items()):
        if (record["status"] != "scheduled"
                or datetime.fromisoformat(record["scheduled_at"]) + timedelta(minutes=5) > now):
            continue
        try:
            article = article_payload(pipeline, idea_id)
            result = pipeline.client().verify_scheduled_publication(article)
            draft_id = record["medium_draft_url"].split("/")[-2]
            url = result.get("url", "")
            if (result.get("anonymous_verified") is not True or result.get("id") != draft_id
                    or not url.startswith(f"https://medium.com/@{pipeline.config['medium_username']}/")
                    or not url.endswith("-" + draft_id)):
                raise Blocked("Anonymous verification did not match the scheduled draft.")
            pipeline.record_publication(idea_id, result)
            record.pop("verification_error", None)
            verified.append(idea_id)
        except Exception as error:
            # A verification outage is not proof of non-publication and never permits resubmission.
            record.update(verification_error=str(error), verification_checked_at=now.isoformat())
            unavailable.append(idea_id)
        pipeline.save()
        save("Record anonymous scheduled-post verification")
    pending = [record for record in pipeline.state["posts"].values()
               if record["status"] == "published" and record.get("maintenance_status") == "pending"]
    for _ in pending:
        maintain_backlog(pipeline, {"stories": [], "scope": "Analytics disabled by configuration"})
        save("Maintain follow-up after confirmed scheduled publication")
    return {"status": "verification_unavailable" if unavailable else "verified",
            "published": verified, "unavailable": unavailable}


def weekly_status(journal, now=None):
    now = now or now_ist()
    records = journal.get("posts", {})
    upcoming = [record for record in records.values()
                if record["status"] == "scheduled"
                and datetime.fromisoformat(record["scheduled_at"]) > now]
    overdue = [record["title"] for record in records.values()
               if record["status"] == "scheduled"
               and datetime.fromisoformat(record["scheduled_at"]) + timedelta(minutes=5) <= now]
    missing, expired = [], []
    for start, batch in journal.get("weekly_batches", {}).items():
        for slot in week_slots(start):
            record = records.get(batch.get("slots", {}).get(slot), {})
            if record.get("status") not in {"scheduled", "published"}:
                (expired if datetime.fromisoformat(slot) <= now else missing).append(slot)
    alerts = []
    if not upcoming:
        alerts.append("No confirmed future Medium schedules; prepared drafts are not a publication buffer.")
    if overdue:
        alerts.append("Due posts await anonymous verification; publication is unconfirmed, not necessarily failed.")
    if expired:
        alerts.append("Assigned publication slots expired without confirmed scheduling; no catch-up posting.")
    if any(record["status"] in UNCERTAIN for record in records.values()):
        alerts.append("An ambiguous attempt requires reconciliation before any more scheduling.")
    return {"cadence": "Weekly Saturday 20:00 IST preparation; Sunday–Saturday 09:00 and 18:00 IST posts",
            "publication_times_ist": list(TIMES),
            "batches": [{"start": start, "assigned_posts": len(batch.get("slots", {})),
                        "prepared_at": batch.get("prepared_at"), "scheduled_at": batch.get("scheduled_at")}
                       for start, batch in journal.get("weekly_batches", {}).items()],
            "confirmed_future_posts": len(upcoming), "coverage_days_at_two_posts_daily": len(upcoming) / 2,
            "overdue_unverified_titles": overdue, "unscheduled_future_slots": missing,
            "expired_unconfirmed_slots": expired, "alerts": alerts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "schedule", "run", "verify", "plan"])
    parser.add_argument("--start", help="First publication date (YYYY-MM-DD); defaults to tomorrow.")
    parser.add_argument("--human-wait-seconds", type=int, default=0,
                        help="Manual run only: keep Edge visible up to 600 seconds for human login/verification.")
    parser.add_argument("--reloaded", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (not 0 <= args.human_wait_seconds <= 600
            or (args.human_wait_seconds and args.command not in {"schedule", "run"})):
        parser.error("Human wait is supported only for schedule/run, between 0 and 600 seconds.")
    if args.command == "plan":
        print(json.dumps(weekly_status(read_json(ROOT / "automation" / "state.json")), indent=2))
        return 0
    runtime = runtime_directory()
    report = {"attempt": "weekly-" + uuid.uuid4().hex, "command": args.command,
              "started_at": now_ist().isoformat(), "status": "running"}
    write_json(runtime / "last-run.json", report)
    if args.command != "verify":
        write_json(runtime / "last-weekly-run.json", report)
    changed = False
    try:
        with execution_lock(ROOT):
            changed = sync_checkout(ROOT)
            if changed:
                if args.reloaded:
                    raise Blocked("Checkout changed twice; wait for the next weekly run.")
            else:
                pipeline = Pipeline()
                if args.human_wait_seconds:
                    from browser_medium import BrowserMedium
                    if pipeline.config.get("publisher") != "browser":
                        raise Blocked("Human verification wait requires the browser publisher.")
                    pipeline.medium = BrowserMedium(ROOT, pipeline.config, args.human_wait_seconds)
                save = lambda message: persist(ROOT, message)
                start = args.start or (now_ist().date() + timedelta(days=1)).isoformat()
                if args.command in {"prepare", "run"}:
                    prepare_batch(pipeline, start, save)
                if args.command in {"schedule", "run"}:
                    report["result"] = schedule_batch(pipeline, start, save, lambda: remote_checkpoint(ROOT))
                elif args.command == "verify":
                    report["result"] = verify_due(pipeline, save)
                else:
                    report["result"] = {"status": "prepared", "batch_start": start, "posts": 14}
                report["status"] = ("blocked" if report["result"]["status"] == "verification_unavailable"
                                    else "success")
    except Exception as error:
        report.update(status="blocked", error=str(error))
        if args.command == "run" and retryable_before_publication(error, ROOT):
            report["retryable_prepublication"] = True
    finally:
        report["finished_at"] = now_ist().isoformat()
        write_json(runtime / "runs" / (report["attempt"] + ".json"), report)
        write_json(runtime / "last-run.json", report)
        if args.command != "verify":
            write_json(runtime / "last-weekly-run.json", report)
    if changed and report["status"] != "blocked":
        return subprocess.call([sys.executable, str(Path(__file__).resolve()),
                                *sys.argv[1:], "--reloaded"])
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
