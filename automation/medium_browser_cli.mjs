import fs from 'node:fs/promises';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { chromium } from 'playwright';
import {
  assertIdentity, collectEngagement, configureSubmission, prepareEditor, publishPrepared, renderArticle, verifyPublished,
} from './medium_browser.mjs';

let input, context, browser, page, draftUrl, candidateUrl;
try {
  let raw = '';
  for await (const chunk of process.stdin) raw += chunk;
  input = JSON.parse(raw);
  if (!/^[a-z0-9_-]+$/i.test(input.username)) throw new Error('Invalid pinned Medium username.');
  if (input.action === 'verify') {
    browser = await chromium.launch({ channel: 'msedge', headless: input.headless ?? false });
    const result = await verifyPublished(browser, input.url, input.article);
    console.log(JSON.stringify({ ok: true, result }));
  } else {
    if (!['me', 'stats', 'publish'].includes(input.action) || !path.isAbsolute(input.profile)) {
      throw new Error('Unsupported browser action or missing dedicated profile.');
    }
    context = await chromium.launchPersistentContext(input.profile, {
      channel: 'msedge', headless: input.headless ?? false,
    });
    page = context.pages()[0] ?? await context.newPage();
    await page.goto('https://medium.com/new-story', { waitUntil: 'domcontentloaded', timeout: 30000 });
    const identity = await assertIdentity(page, input.username);
    if (input.action === 'me') {
      console.log(JSON.stringify({ ok: true, result: identity }));
    } else if (input.action === 'stats') {
      console.log(JSON.stringify({ ok: true, result: await collectEngagement(page) }));
    } else {
      if (!/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,119}$/.test(input.attempt)) throw new Error('Invalid run identifier.');
      const article = {
        ...input.article, username: input.username,
        ...renderArticle(input.article.content, input.article.imageUrl),
        caption: `AI-assisted illustration: ${input.article.illustration.caption}`,
      };
      draftUrl = await prepareEditor(page, article);
      article.draftUrl = draftUrl;
      const directory = path.join(input.output, input.attempt);
      await fs.mkdir(directory, { recursive: true });
      await fs.writeFile(path.join(directory, 'prepared.json'), JSON.stringify({ draft_url: draftUrl }));
      await page.screenshot({ path: path.join(directory, 'prepared.png'), fullPage: true });
      await configureSubmission(page, article);
      candidateUrl = await publishPrepared(page, article, async () => {
        const state = JSON.parse(await fs.readFile(path.join(input.root, 'automation', 'state.json'), 'utf8'));
        const record = state.posts[input.idea_id];
        const config = JSON.parse(await fs.readFile(path.join(input.root, 'automation', 'config.json'), 'utf8'));
        if (record?.status !== 'publishing' || record.attempt !== input.attempt
            || record.medium_user_id !== input.username || config.medium_username !== input.username
            || !config.allow_browser_publication || !config.allow_unreviewed_ai_publication) {
          throw new Error('The durable browser publication claim or authorization changed.');
        }
        const git = (...args) => execFileSync('git', args,
          { cwd: input.root, encoding: 'utf8', timeout: 30000, stdio: ['ignore', 'pipe', 'pipe'] }).trim();
        if (git('status', '--porcelain', '--untracked-files=all')
            || git('rev-parse', 'HEAD') !== git('ls-remote', '--exit-code', 'origin', 'refs/heads/main').split(/\s+/)[0]) {
          throw new Error('Publication claim must be clean and synchronized with origin/main.');
        }
        const marker = await fs.open(path.join(directory, 'publish-clicked.json'), 'wx');
        try {
          await marker.writeFile(JSON.stringify({ draft_url: draftUrl, attempt: input.attempt }));
          await marker.sync();
        } finally { await marker.close(); }
      });
      const result = await verifyPublished(context.browser(), candidateUrl, article);
      console.log(JSON.stringify({ ok: true, result: { ...result, medium_draft_url: draftUrl } }));
    }
  }
} catch (error) {
  const current = page?.url()?.split('?')[0];
  if (!draftUrl && /^https:\/\/medium\.com\/p\/[a-f0-9]+\/edit$/.test(current ?? '')) draftUrl = current;
  const title = await page?.title().catch(() => '');
  console.log(JSON.stringify({ ok: false, error: `${error.message} Page: ${title ?? ''} ${current ?? ''}`,
    draft_url: draftUrl, candidate_url: candidateUrl ?? current }));
  process.exitCode = 1;
} finally {
  await context?.close();
  await browser?.close();
}
