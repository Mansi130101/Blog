# Blog automation

One eligible idea per run, in backlog order. The workflow can generate and publish
without per-post approval **after initial account setup**, but live publication is
disabled by default. Medium's API is unsupported; credentials cannot be provisioned
by this repository, and working legacy API access is not guaranteed.

## Structure and behavior

- `BLOG_IDEAS.md` is the canonical queue. Generation adds an identifier comment;
  preserve it when editing a title. Only confirmed publication checks an item off.
- `automation/config.json` holds non-secret editorial settings and publishing opt-ins.
- `automation/state.json` is the durable publication journal. Never delete or reset it
  to retry a post.
- `posts/drafts/<idea-id>.md` is the canonical generated article. The journal stores
  its title and tags; generation reuses an existing ready draft.
- `automation/evidence/<idea-id>.md`, when supplied, contains actual author notes or
  experiment results. All 15 story/experiment prompts wait for this evidence.
  Do not commit private information. Notes are not automatic proof of correctness.
- `.github/workflows/blog-automation.yml` tests on relevant pushes and offers manual
  `plan`, `check-generator`, `generate`, and `publish` modes.

Every generated article has a short italic AI footer. It also has a brief disclosure
at the beginning: Medium asks for disclosure within the first two paragraphs, so a
footer alone is insufficient. Neither Markdown nor Medium's legacy API guarantees
a smaller font size; italics provide understated formatting.

The generator is Copilot CLI, run outside the checkout with no model tools and
without publishing or repository-write tokens in its environment. Generated links
must come from the configured reference list. Prompts are passed over standard input
to avoid Windows command-wrapper quoting problems; off-topic titles are rejected.
These are mechanical checks, **not**
a guarantee of factual correctness, originality, or compliance. No LLM reviewer can
certify those properties. The publishing opt-in explicitly acknowledges that risk.

## Local checks

```powershell
python -m unittest discover -s automation -p "test_*.py" -v
python automation\blog_pipeline.py plan
```

With an authenticated Copilot CLI, `python automation\blog_pipeline.py generate`
generates one draft but never publishes. No Python packages are needed.

## Credentials and one-time activation

1. **GitHub account:** use the account that owns or administers this repository.
   Verify `.permissions.admin` with the command below. A different signed-in
   account may read the public repo without access to Actions settings or secrets;
   Git push can use a separate credential.
   Switching `gh` accounts is an explicit account change, not something the
   automation does silently.

   ```powershell
   gh auth status --hostname github.com
   gh auth switch --hostname github.com --user Mansi130101
   gh api repos/Mansi130101/Blog --jq ".permissions"
   ```

   If the owner account is not signed in, use `gh auth login --hostname github.com`
   and complete GitHub's authorization. Adding workflows through Git over HTTPS
   may require the OAuth `workflow` scope:
   `gh auth refresh --hostname github.com --scopes repo,workflow`.
   Additional scopes do not give a different account ownership of this repository.
   Do not log out, replace Git credentials, or change global Git identity.

2. **Generator:** create a dedicated credential supported by Copilot CLI with
   Copilot access and, for a fine-grained PAT, the **Copilot Requests** permission.
   Store it as the Actions secret `BLOG_COPILOT_TOKEN`. Classic PATs are not
   supported by Copilot CLI. The workflow's ordinary `GITHUB_TOKEN` is not assumed
   to provide Copilot access. Existing local CLI login does not authenticate a
   fresh GitHub-hosted runner.

3. **Medium:** if this account already has an integration token, store it as the
   Actions secret `MEDIUM_TOKEN`. Check Medium account settings for legacy
   Integration Tokens. The archived documentation does not establish that new
   tokens are still available to this account. If the option is absent and no
   usable token exists, ask Medium support whether account access is possible;
   there is no verified, supported new-integration path here. Do not copy browser
   cookies, bypass login challenges, or paste tokens into chat, files, or commands.

   Secret entry prompts hide input:

   ```powershell
   gh secret set BLOG_COPILOT_TOKEN --repo Mansi130101/Blog
   gh secret set MEDIUM_TOKEN --repo Mansi130101/Blog
   ```

4. **Dry run:** allow GitHub Actions in repository settings, then dispatch `plan`,
   `check-generator`, and `generate`. The generator check makes one small real
   model request on a fresh runner without modifying drafts, the journal, or
   Medium. Merely reusing an existing draft does not validate the token.
   Ensure the workflow can commit with `contents: write` and the
   branch's rules allow that push.

   ```powershell
   gh workflow run blog-automation.yml --repo Mansi130101/Blog -f mode=plan
   gh workflow run blog-automation.yml --repo Mansi130101/Blog -f mode=check-generator
   gh workflow run blog-automation.yml --repo Mansi130101/Blog -f mode=generate
   gh run list --repo Mansi130101/Blog --workflow blog-automation.yml --limit 5
   ```

5. **Publication:** only if legacy access actually works, set both
   `allow_unsupported_medium_api` and `allow_unreviewed_ai_publication` to `true`
   in `automation/config.json` and commit. The non-writing `preflight` command
   checks `GET /v1/me` against the pinned Medium username before generation or
   publication. The workflow does not configure a paywall; fully AI-generated
   articles must remain outside Medium's Partner Program paywall. Confirm account
   behavior separately: the unsupported API does not provide a verified paywall
   eligibility control.

6. **Schedule:** the committed cron is Mondays at **09:00 India time / 03:30 UTC**,
   one article per run, not a bulk drain of all ideas. It is dormant until:

   ```powershell
   gh variable set BLOG_AUTOMATION_MODE --repo Mansi130101/Blog --body generate
   gh variable set BLOG_AUTOMATION_ENABLED --repo Mansi130101/Blog --body true
   ```

   Change `BLOG_AUTOMATION_MODE` to `publish` only after the prerequisites above.
   Set `BLOG_AUTOMATION_ENABLED` to `false` to pause scheduled generation/publication.
   A scheduled run may be delayed by GitHub; public-repository schedules can also
   be disabled after prolonged inactivity. This is not a precise delivery SLA.

## Duplicate prevention and recovery

The job serializes runs. It commits the draft, then commits and pushes a
`publishing` claim **before** the Medium POST. Immediately before posting, it
requires a clean checkout whose HEAD matches `origin/main`. Failed Git pushes stop
publication. The HTTP client never automatically retries a POST or follows a
redirect carrying the token.

A timeout, malformed result, or crash leaves `publishing` or
`needs_reconciliation`. Further runs stop rather than risk a duplicate. Compare
the journal and Medium's actual account state, then record the existing post's ID
and URL if it was created. Only reset a claim to `ready` after independently
confirming no article was created. A public post cannot be fully undone.

Keep the journal and drafts in version control. Do not run independent publishers
against copies of this repo; the GitHub concurrency group only coordinates this
workflow, not unrelated systems. A local exclusive lock also prevents overlapping
commands in the same checkout. If a process crashes and leaves its Git-directory
`blog-automation.lock`, inspect the process and journal before removing that exact
lock file; never treat an old timestamp alone as permission to remove it.

## What has and has not been tested

The test suite exercises the complete flow with a fake publisher, missing evidence,
wrong identity, invalid content, remote-checkpoint failure, and a lost response
after a simulated creation. It does not publish to Medium.

A separate local smoke test successfully generated a 573-word JSON/Markdown draft
with Copilot CLI, and an unauthenticated Medium `/v1/me` probe returned HTTP 401.
The repository's generation adapter was then run against the first real backlog
idea; the generated draft is committed under `posts/drafts`. Testing caught an
off-topic response while prompts were passed as command arguments. Prompts now use
standard input, and mismatched titles are rejected before persistence. Rerunning
generation reuses the saved draft. Recheck the adapter when changing CLI versions.
No authenticated Medium publication or scheduled cloud run is claimed by these tests.

The [initial GitHub Actions push run](https://github.com/Mansi130101/Blog/actions/runs/52252188210)
also passed the tests and offline plan on a hosted runner. The publishing job was
not enabled by that push. A manual `plan` dispatch with the initially active local
`gh` account returned HTTP 403, as did attempts to inspect Actions settings and
secrets. Use the authorized owner account for activation; Git push already works
and does not need its credential replaced.

After switching to the authorized owner account, a
[live publishing test](https://github.com/Mansi130101/Blog/actions/runs/52254887726)
successfully dispatched and passed all 18 tests. It stopped at publishing
preflight because `MEDIUM_TOKEN` was empty or unavailable to the job. No Medium
POST was made; the first draft remains `ready` and its checklist item is unchecked.
Secret names appearing in `gh secret list` do not establish that their values are
valid or nonempty. The generator secret was not exercised by this run because
preflight stopped first. Publishing opt-ins were restored to `false` after the
test, and the recurring schedule remains disabled.

Sources:

- [Medium API: unsupported; no new OAuth integrations](https://github.com/Medium/medium-api-docs)
- [Medium AI policy: disclosure, factuality, and paywall restrictions](https://help.medium.com/hc/en-us/articles/22576852947223-Artificial-Intelligence-AI-content-policy)
- [Medium rules: duplicate content and spam](https://policy.medium.com/medium-rules-30e5502c4eb4)
