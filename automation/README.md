# Blog automation

Medium is the destination, not GitHub Pages. A bounded Windows worker uses the
owner-authorized Edge profile, Copilot CLI, and Playwright. Once weekly it prepares
14 distinct illustrated articles and schedules them natively in Medium. Medium,
not the laptop, owns their future publication times.

The first live browser publication was verified anonymously:
[What happens inside a neural network?](https://medium.com/@mansiuniyal130101/what-happens-inside-a-neural-network-1d6b21a5b83e).
Do not overwrite its subsequent manual improvements or publish it again as a test.

## Canonical files

- `BLOG_IDEAS.md`: the queue. Preserve `<!-- idea: ID -->` markers when editing.
  Only confirmed publication checks an item off and adds its public link.
- `config.json`: non-secret publishing opt-ins and editorial settings.
- `state.json`: durable publication claims, outcomes, and follow-up maintenance.
  Never reset it to retry a potentially completed publication.
- `EDITORIAL_GUIDE.md`: prompt-loaded writing requirements.
- `posts/drafts/<id>.md` and `posts/illustrations/<id>.png`: canonical article
  and original diagram, committed and pushed before publication.
- `evidence/<id>.md`: actual author evidence for personal stories and experiments.
  Never invent experiences or results, or commit private author notes.

New posts use a concrete hook, clear sections, a worked example, an original
illustration with alt text and a native caption, a short **Your turn** exercise
and question, and 3-5 final **Summary notes** bullets. Eligible themes rotate.
An existing ready draft takes precedence; weekly preparation excludes drafts already
assigned to another slot so it can fill the entire week.
Illustrations use numbered flows, alternating reading paths, or panel grids with
four palettes. New drafts never repeat the preceding illustration's layout or
palette. Existing published images are preserved; legacy specifications remain
readable. Numbers indicate explanation order, not measured time or causality.
The generator also seeks a relevant Hindu/Sanatan katha or scriptural teaching
to retell in accessible language, with a named source and a clear connection
to the story. It must not invent details, treat interpretation as scientific
proof, or force an irrelevant analogy. The guide provides a sourced starting
point; automated checks cannot verify scriptural or interpretive accuracy.

**Preview/end-note preference:** use the real opening as the preview description.
Do not put AI-disclosure text in that description or at the article beginning.
Add `*AI-generated content.*` only at the end. Italics are understated; Medium
does not guarantee a smaller body font. The diagram retains its separate
AI-assisted attribution. Medium's guidance asks for early disclosure, so this
explicit owner-selected end-only placement may not meet its guidance.

Mechanical tests cannot guarantee factual correctness, originality, policy
compliance, or that unreviewed AI prose is ready for publication.

## Weekly preparation and independent publication

Preparation runs **Saturday at 20:00 India time**, filling Sunday–Saturday with
posts at **09:00 and 18:00 India time daily**. The canonical weekly UTC cron is
`30 14 * * 6` in `.github/workflows/blog-automation.yml`; the Windows installer
derives its weekly trigger from that value. `weekly_worker.py` defines the daily
publication slots, also used to derive read-only verification triggers. Do not
enable a second hosted publisher. Green GitHub runs mean tests passed, not that
posts were scheduled or published; hosted browser publication remains rejected.

With the existing local Python/Pillow, Node.js 22+, installed Edge, and authorized
Copilot/Git credentials:

```powershell
python -m unittest discover -s automation -p "test_*.py" -v
Push-Location automation
npm test
Pop-Location
python automation\local_worker.py check
.\automation\install-local.ps1
```

For a fresh checkout, install `automation\requirements.txt` in a project virtual
environment and run `npm ci --ignore-scripts` from `automation` first.
The installer records the selected Python executable and PATH outside Git.
Run it from the intended environment. No global identity or credentials change.

Three limited, current-user Windows tasks belong to this setup:
`Blog-Medium-Autopublish` (weekly preparation and scheduling, despite its legacy
name), `Blog-Medium-Verify` (anonymous, read-only checks at 09:15 and 18:15 IST),
and `Blog-Automation-Status` (read-only dashboard now and at owner logon).
Installation starts neither scheduling nor verification. Overlapping task starts
are ignored, and a checkout lock also prevents different workers overlapping.
The weekly worker has a three-hour limit; verification has a two-hour limit.
There is no automatic submission retry after a claim or ambiguous result. For a confirmed
temporary Git fetch or browser network failure proven to be before publication,
each scheduled run retries up to three times, after 3, 6, and 8 minutes
(subject to the task limit). A
Cloudflare challenge, authentication problem, changed account, unknown error, or
uncertain publication stops immediately rather than repeatedly contacting or
trying to bypass the protection.
If this week's batch was already explicitly prepared, reinstalling skips tonight's
weekly trigger. Resume that same batch manually after resolving access; the next
automatic batch runs the following Saturday.

Status: **http://127.0.0.1:8765/**, `/health`, and `/status`. There are no HTTP
publishing, editing, or browser-control endpoints. The dashboard shows last-run
errors, journal outcomes, queue readiness, upcoming confirmed schedules, expired
unscheduled slots, and overdue unverified articles. Missing verification is not
proof that a post failed to publish. No private engagement counts are exposed.
The last weekly batch result is kept separately so a successful read-only check
cannot hide a scheduling failure.
Check Windows Task Scheduler for current enabled/next-run state.

This is not a cloud deployment or a Windows system service: the host must remain
awake and the owner logged in for preparation/scheduling and verification. Once
Medium confirms a schedule, publication does not require this host to be awake.
Browser windows may appear during a run. Headless
access failed during setup; normal Edge is used rather than attempting to bypass
platform controls. Network access, a clean synchronized `main`, and valid Medium,
Copilot, and Git credentials remain necessary. No always-on availability is promised.

## Resumable seven-day batch

Preparation does not open Medium or require browser access. Each draft, image,
and unique slot assignment is committed and pushed before continuing. Personal
stories without real evidence remain ineligible. A generator failure preserves
completed drafts; resuming the same batch does not regenerate or reassign them.

```powershell
# Use the same explicit start date when resuming a partially completed week.
python automation\weekly_worker.py prepare --start 2027-01-03
python automation\weekly_worker.py schedule --start 2027-01-03
# Human-assisted attempt: leave the opened Edge window open and resolve any
# login/verification yourself. No challenge interaction is automated.
python automation\weekly_worker.py schedule --start 2027-01-03 --human-wait-seconds 600
# Or perform both phases; the default publication start is tomorrow.
python automation\weekly_worker.py run --start 2027-01-03
# No publishing or scheduling side effects:
python automation\weekly_worker.py verify
python automation\weekly_worker.py plan
```

The batch spans seven full days, not the remaining days of the calendar week.
Human waiting is an explicit manual-run option only; unattended tasks still stop
on challenges. Waiting does not bypass a block or guarantee access.
All 14 assignments must be prepared before scheduling starts. Expired slots are
not moved or published in a catch-up burst. Scheduling uses the web-only
[Medium native scheduler](https://help.medium.com/hc/en-us/articles/216650227-Schedule-to-publish),
with a browser context explicitly set to India time. Medium documents publication
within five minutes of the chosen time; subsequent edits still affect the scheduled
story and do not cancel its schedule.

The journal transitions `ready` → `scheduling` → `scheduled` → `published`.
Before the final scheduling click, its claim must be pushed, the worktree clean,
the exact account pinned, and the target slot unchanged. An exclusive, flushed
`schedule-clicked.json` marker records the one submission. Scheduling success is
accepted only after reloading the saved draft and verifying an explicit schedule
and its exact date/time. Changed or unsupported controls stop rather than guessing.
An ambiguous result becomes `needs_reconciliation`; never resubmit it blindly.
An explicitly reported failure before any submission marker/click leaves the
draft `ready`, with its failed attempt recorded; it is not retried in that run.
Only anonymous confirmation of the public article checks the backlog item off.
Read-only verification also adds a follow-up after confirmed publication.

The following immediate-publication commands are retained for compatibility,
but are **not invoked by any installed task**:

`python automation\local_worker.py run` performs one real publication cycle;
do not use it as a harmless connectivity check. It locks this checkout, safely
fast-forwards clean `main`, checks the exact Medium account, attempts a read-only
engagement sample, finishes pending follow-up maintenance, generates/reuses one
eligible article, pushes the draft and unique claim, publishes once, and pushes
the outcome. After success it adds one novel, interactive follow-up to the queue.

`python automation\local_worker.py maintain` only maintains a previously
published article's backlog. Maintenance has its own durable completion marker;
failure or restart must not republish a completed article or add duplicate ideas.

Engagement collection reads the authenticated Stats table: lifetime presentations,
views, and reads for up to ten recent rows, with timestamp and scope. Missing
values remain `null`. Counts are not age-normalized; new posts and small samples
do not prove popularity. Follow-up generation uses an observational signal only
when at least 100 views are measured. Otherwise it selects a useful evergreen
angle without claiming readers requested it. No fake comments or engagement.
Analytics are currently paused with `collect_engagement: false` in `config.json`:
worker runs skip Stats entirely, and maintenance ignores previously cached metrics.
The manual browser helper opens only `https://medium.com/new-story`.

Private metrics, browser credentials, screenshots and runtime reports remain
under `%LOCALAPPDATA%\BlogAutomation` or `%LOCALAPPDATA%\BlogMediumBrowser`,
never in Git. Stats access encountered a real Cloudflare block during native
driver testing. Analytics failure is recorded as unavailable and does not invent
counts or alone block an otherwise safe publication.

## Ownership, pause and recovery

The pinned destination is `@mansiuniyal130101`; another account stops the run.
The worker uploads the local PNG, preserves alt text/caption and summary bullets,
sets a topic-only preview, selects exact existing topics, disables subscriber
email, and verifies free public access anonymously. It neither purchases tools
nor enables a paywall.

Pause future owned tasks without terminating an in-progress publication:

```powershell
.\automation\install-local.ps1 -Pause
```

Re-run the installer to enable future slots again. It refuses to overwrite tasks
with different ownership metadata. No catch-up posting burst is enabled.

For expired login or a human challenge, use `.\automation\open-browser.ps1`,
complete it yourself in the dedicated profile, verify the correct account, then
close that browser before a worker run. Do not share that profile with unrelated
automation, copy cookies, expose a debugging port, or bypass a CAPTCHA.
An ordinary manual login does not guarantee that Cloudflare accepts automation.

Before the final click, the journal claim must be committed, pushed, clean and
still synchronized with live `origin/main`. An exclusive, flushed local click
marker prevents repeating the same submission. A timeout or crash after claiming
leaves `publishing` or `needs_reconciliation`; subsequent runs stop. Inspect
Medium and local run artifacts and record the actual post ID/URL. Reset to ready
only after independently confirming no public article was created.

If Git push fails, preserve the local commit/journal and resolve synchronization;
do not discard it to make the worker run. A stale Git-directory
`blog-automation.lock` must be checked against actual running work and journal
state before removing that exact file. Age alone is not disposal authorization.

Copilot runs outside this checkout with no model tools and without publishing
tokens in its environment. Local runs use current-user CLI authentication.
Hosted generation uses the dedicated `BLOG_COPILOT_TOKEN` Actions secret;
secret values cannot be retrieved from GitHub after saving. `MEDIUM_TOKEN` is
unnecessary for browser publication; legacy API opt-in remains disabled.
