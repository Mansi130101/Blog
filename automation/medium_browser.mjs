import { Marked, Renderer } from 'marked';

export const IMAGE_ANCHOR = 'BLOG_ILLUSTRATION_ANCHOR';

function assertTextEncoding(content) {
  if (/\uFFFD|\u00c3[\u0080-\u00bf]|\u00e2[\u0080-\u00bf]/u.test(content)) {
    throw new Error('Article text contains corrupted Unicode; restore it from the UTF-8 draft.');
  }
}

function openingParagraph(content) {
  const plain = tokens => tokens.map(token => token.type === 'image' ? ''
    : token.tokens ? plain(token.tokens) : token.text ?? '').join('');
  for (const token of new Marked().lexer(content)) {
    if (token.type !== 'paragraph') continue;
    const text = canonical(plain(token.tokens));
    if (!text || /^(?:AI-generated content|AI-assisted illustration|This article was generated)/i.test(text)) continue;
    return text;
  }
  throw new Error('Article needs a topic-focused preview description.');
}

export function previewDescription(content) {
  assertTextEncoding(content);
  const text = openingParagraph(content);
  if (text.length <= 140) return text;
  const shortened = text.slice(0, 137);
  return shortened.slice(0, shortened.lastIndexOf(' ')) + '...';
}

export function renderArticle(content, imageUrl) {
  assertTextEncoding(content);
  if (content.includes(IMAGE_ANCHOR)) throw new Error('Article contains a reserved image marker.');
  const renderer = new Renderer();
  let images = 0;
  renderer.html = () => { throw new Error('Raw HTML is not permitted in article Markdown.'); };
  renderer.image = ({ href }) => {
    if (href !== imageUrl || ++images !== 1) throw new Error('Unexpected article image.');
    return IMAGE_ANCHOR;
  };
  renderer.link = function ({ href, tokens }) {
    const url = new URL(href);
    if (!['https:', 'http:'].includes(url.protocol)) throw new Error('Unsupported article link.');
    const escaped = url.href.replaceAll('&', '&amp;').replaceAll('"', '&quot;');
    return `<a href="${escaped}">${this.parser.parseInline(tokens)}</a>`;
  };
  const html = new Marked({ renderer }).parse(content);
  if (images !== 1) throw new Error('Article must contain exactly one original illustration.');
  return { html, text: content.replace(/!\[[^\]\n]*\]\([^)]+\)/, IMAGE_ANCHOR),
    preview: previewDescription(content) };
}

export function canonical(value) {
  return value.replace(/[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"')
    .replace(/\s*([\u2013\u2014])\s*/g, '$1')
    .replace(/\s+/g, ' ').trim();
}

export async function waitForHumanEditor(page, seconds = 0) {
  if (!Number.isInteger(seconds) || seconds < 0 || seconds > 600) {
    throw new Error('Human verification wait must be between 0 and 600 seconds.');
  }
  if (!seconds) return;
  await page.bringToFront();
  // Only wait for the editor. Login and challenge controls are left entirely to the human.
  await page.getByTestId('editorTitleParagraph').waitFor({ state: 'visible', timeout: seconds * 1000 });
}

export async function assertIdentity(page, username) {
  const text = await page.locator('body').innerText();
  if (/attention required|verify you are human|cloudflare.*(?:challenge|blocked)|captcha/i.test(text)
      || /attention required.*cloudflare/i.test(await page.title())) {
    throw new Error('Medium requires a human login or Cloudflare challenge; no automatic retry.');
  }
  await page.getByTestId('editorTitleParagraph').waitFor({ state: 'visible', timeout: 30000 });
  await page.locator('button[data-action="open-userActions"]').click();
  const profile = page.getByRole('menu').locator('a[href^="https://medium.com/@"]').first();
  await profile.waitFor({ state: 'visible' });
  const href = await profile.getAttribute('href');
  await page.keyboard.press('Escape');
  if (href !== `https://medium.com/@${username}`) {
    throw new Error(`Wrong Medium account: ${href}; expected @${username}.`);
  }
  return { id: username, username };
}

export async function prepareEditor(page, article) {
  const editor = page.getByRole('textbox');
  const title = page.getByTestId('editorTitleParagraph');
  const existing = canonical(await title.innerText());
  const paragraphs = await page.getByTestId('editorParagraphText').allTextContents();
  if (!['', 'Title'].includes(existing) || paragraphs.length !== 1
      || !['', 'Tell your story…'].includes(canonical(paragraphs[0]))) {
    throw new Error('Refusing to overwrite an existing Medium draft.');
  }
  await page.getByTestId('editorParagraphText').first().click();
  await editor.evaluate((element, payload) => {
    const data = new DataTransfer();
    data.setData('text/html', payload.html);
    data.setData('text/plain', payload.text);
    element.dispatchEvent(new ClipboardEvent('paste', {
      clipboardData: data, bubbles: true, cancelable: true,
    }));
  }, article);
  const anchor = page.getByText(IMAGE_ANCHOR, { exact: true });
  await anchor.waitFor({ state: 'visible' });
  await title.click();
  await page.keyboard.type(article.title);
  await anchor.click();
  await page.keyboard.press('Home');
  await page.keyboard.press('Shift+End');
  await page.keyboard.press('Backspace');
  await page.getByRole('button', { name: 'Add an image, video, embed, or new part', exact: true }).click();
  const choosing = page.waitForEvent('filechooser');
  await page.getByRole('button', { name: 'Add an image', exact: true }).click();
  await (await choosing).setFiles(article.imagePath);
  const figure = page.locator('article figure');
  await figure.locator('img').waitFor({ state: 'visible' });
  await page.waitForFunction(() => {
    const image = document.querySelector('article figure img');
    return image?.complete && image.naturalWidth > 0
      && /^https:\/\/(?:cdn-images-\d\.medium\.com|miro\.medium\.com)\//.test(image.src);
  });
  await figure.locator('img').click();
  await page.getByRole('button', { name: 'Alt text', exact: true }).click();
  await page.getByRole('heading', { name: 'Alternative text', exact: true }).waitFor();
  await page.getByRole('textbox').last().click();
  await page.keyboard.type(article.illustration.alt);
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await figure.locator('img').click();
  await figure.locator('figcaption').click();
  await page.keyboard.type(article.caption);
  const duplicate = page.locator('article p.graf--p').filter({ hasText: 'AI-assisted illustration:' });
  if (await duplicate.count() !== 1 || canonical(await duplicate.innerText()) !== canonical(article.caption)) {
    throw new Error('Illustration caption is missing or ambiguous.');
  }
  await duplicate.evaluate(element => {
    const range = document.createRange();
    range.selectNodeContents(element);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  });
  await page.keyboard.press('Backspace');
  await title.click();
  await page.getByText('Saved', { exact: true }).waitFor({ state: 'visible', timeout: 30000 });
  await verifyEditor(page, article);
  return page.url().split('?')[0];
}

export async function verifyEditor(page, article) {
  const editor = page.getByRole('textbox');
  if (canonical(await page.getByTestId('editorTitleParagraph').innerText()) !== canonical(article.title)) {
    throw new Error('The saved Medium title differs from the article.');
  }
  const text = await editor.innerText();
  assertTextEncoding(text);
  if (!canonical(text).includes(openingParagraph(article.content ?? article.text))) {
    throw new Error('The opening paragraph was not preserved in the saved Medium draft.');
  }
  for (const required of [article.footer, 'Summary notes']) {
    if (!canonical(text).includes(canonical(required))) throw new Error(`Missing article section: ${required}`);
  }
  if (text.includes(IMAGE_ANCHOR)) throw new Error('The illustration has not been uploaded.');
  const figure = page.locator('article figure');
  if (await figure.count() !== 1
      || await figure.locator('img').getAttribute('alt') !== article.illustration.alt
      || canonical(await figure.locator('figcaption').innerText()) !== canonical(article.caption)) {
    throw new Error('Illustration, alt text, or caption was not preserved.');
  }
  const bullets = await editor.locator('ul').last().locator('li').count();
  if (bullets < 3 || bullets > 5) throw new Error('Summary bullets were not preserved.');
}

export async function configureSubmission(page, article) {
  await page.getByRole('button', { name: 'Publish', exact: true }).click();
  const preview = page.getByRole('textbox', { name: 'Story preview title', exact: true });
  await preview.waitFor({ state: 'visible', timeout: 30000 });
  if (canonical(await preview.inputValue()) !== canonical(article.title)) throw new Error('Wrong story preview.');
  await page.getByRole('textbox', { name: 'Story preview subtitle', exact: true }).fill(article.preview);
  if (/\b(member-only|paywall)\b/i.test(await page.locator('body').innerText())) {
    throw new Error('Access settings changed; confirm free-public access before publishing AI-generated text.');
  }
  await page.getByRole('checkbox').uncheck();
  for (const tag of [...new Set(article.tags)]) {
    await page.getByRole('combobox').fill(tag);
    await page.getByRole('option').first().waitFor({ state: 'visible', timeout: 15000 });
    const options = await page.getByRole('option').allTextContents();
    const index = options.findIndex(option => canonical(option.replace(/\s*\([^)]*\)\s*$/, ''))
      .toLowerCase() === canonical(tag).toLowerCase());
    if (index < 0) throw new Error(`No exact Medium topic match for "${tag}".`);
    await page.getByRole('option').nth(index).click();
  }
  if (await page.getByRole('checkbox').isChecked()) throw new Error('Subscriber email must be disabled.');
}

export async function publishPrepared(page, article, beforeClick) {
  const check = await page.context().newPage();
  try {
    await check.goto('https://medium.com/new-story', { waitUntil: 'domcontentloaded', timeout: 30000 });
    await assertIdentity(check, article.username);
  } finally {
    await check.close();
  }
  const draftId = article.draftUrl.match(/^https:\/\/medium\.com\/p\/([a-f0-9]+)\/edit$/)?.[1];
  if (!draftId || new URL(page.url()).pathname !== `/p/${draftId}/submission`) {
    throw new Error('Not on the claimed draft confirmation page.');
  }
  if (canonical(await page.getByRole('textbox', { name: 'Story preview title', exact: true }).inputValue())
      !== canonical(article.title) || await page.getByRole('checkbox').isChecked()) {
    throw new Error('Publication settings changed before the final click.');
  }
  await beforeClick();
  // Never retry this click. A timeout afterwards requires journal reconciliation.
  await page.getByRole('button', { name: 'Publish', exact: true }).click({ timeout: 15000 });
  await page.waitForURL(`https://medium.com/@${article.username}/**`, { timeout: 60000 });
  const url = new URL(page.url());
  if (!url.pathname.endsWith(`-${draftId}`)) throw new Error('Published URL does not match the claimed draft.');
  return url.origin + url.pathname;
}

export function scheduleParts(scheduledAt) {
  if (!/^\d{4}-\d{2}-\d{2}T(?:09|18):00:00\+05:30$/.test(scheduledAt)
      || !Number.isFinite(Date.parse(scheduledAt))
      || new Date(Date.parse(scheduledAt) + 330 * 60000).toISOString().slice(0, 16)
        !== scheduledAt.slice(0, 16)) {
    throw new Error('Schedule must be a 09:00 or 18:00 India-time slot.');
  }
  return { date: scheduledAt.slice(0, 10), time: scheduledAt.slice(11, 16) };
}

async function scheduleInputs(page) {
  let date = page.locator('input[type="date"]');
  let time = page.locator('input[type="time"]');
  if (await date.count() === 0) date = page.getByRole('textbox', { name: /^(?:publish )?date$/i });
  if (await time.count() === 0) time = page.getByRole('textbox', { name: /^(?:publish )?time$/i });
  if (await date.count() !== 1 || await time.count() !== 1) {
    throw new Error('Medium scheduling controls changed; inspect the date and time inputs manually.');
  }
  return { date, time };
}

export async function configureSchedule(page, scheduledAt) {
  const parts = scheduleParts(scheduledAt);
  if (await page.evaluate(() => new Date().getTimezoneOffset()) !== -330) {
    throw new Error('Medium scheduling timezone is not India time.');
  }
  await page.getByRole('button', { name: 'Schedule for later', exact: true }).click();
  const inputs = await scheduleInputs(page);
  await inputs.date.fill(parts.date);
  await inputs.time.fill(parts.time);
  await inputs.time.press('Tab');
  if (await inputs.date.inputValue() !== parts.date || await inputs.time.inputValue() !== parts.time) {
    throw new Error('Medium did not retain the requested date and time.');
  }
}

export async function verifyScheduled(page, article, scheduledAt) {
  const parts = scheduleParts(scheduledAt);
  await page.goto(article.draftUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await verifyEditor(page, article);
  const notices = await page.getByText(/\bscheduled (?:to publish|for|on)\b/i).evaluateAll(
    elements => elements.filter(element => !element.closest('article')).map(element => element.textContent));
  const text = canonical(notices.join(' ')).toLowerCase();
  if (!text) {
    throw new Error('Medium did not persist an explicit scheduled-story confirmation.');
  }
  const moment = new Date(scheduledAt);
  const timestamp = await page.locator('time[datetime]').evaluateAll(
    elements => elements.filter(element => !element.closest('article')).map(element => element.getAttribute('datetime')));
  if (timestamp.some(value => Date.parse(value) === moment.getTime())) return;
  const dates = ['long', 'short'].flatMap(month => [
    new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Kolkata', year: 'numeric', month, day: 'numeric' }).format(moment),
    new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', year: 'numeric', month, day: 'numeric' }).format(moment),
  ]);
  const compact = value => canonical(value).toLowerCase().replace(/[,\s]/g, '');
  const times = [parts.time, new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Kolkata', hour: 'numeric', minute: '2-digit', hour12: true,
  }).format(moment)];
  if (dates.some(value => compact(text).includes(compact(value)))
      && times.some(value => compact(text).includes(compact(value)))) return;
  throw new Error('Scheduled story exists, but its exact date and time could not be verified; reconcile manually.');
}

export async function schedulePrepared(page, article, scheduledAt, beforeClick) {
  const draftId = article.draftUrl.match(/^https:\/\/medium\.com\/p\/([a-f0-9]+)\/edit$/)?.[1];
  if (!draftId || new URL(page.url()).pathname !== `/p/${draftId}/submission`) {
    throw new Error('Not on the claimed draft scheduling page.');
  }
  const parts = scheduleParts(scheduledAt);
  const inputs = await scheduleInputs(page);
  if (await inputs.date.inputValue() !== parts.date || await inputs.time.inputValue() !== parts.time
      || canonical(await page.getByRole('textbox', { name: 'Story preview title' }).inputValue())
        !== canonical(article.title) || await page.getByRole('checkbox').isChecked()) {
    throw new Error('Scheduling settings changed before the final click.');
  }
  await beforeClick();
  // Scheduling is a publication side effect. Never retry an ambiguous final click.
  await page.getByRole('button', { name: 'Schedule to publish', exact: true }).click({ timeout: 15000 });
  await page.getByText(/scheduled (?:to publish|for|on)/i).first().waitFor({ timeout: 30000 });
  await verifyScheduled(page, article, scheduledAt);
  return { medium_draft_url: article.draftUrl, scheduled_at: scheduledAt, scheduling_confirmed: true };
}

export async function verifyPublished(browser, url, article) {
  const parsed = new URL(url);
  if (parsed.origin !== 'https://medium.com' || !parsed.pathname.startsWith(`/@${article.username}/`)) {
    throw new Error('Publication URL is outside the pinned Medium account.');
  }
  const guest = await browser.newContext();
  try {
    const page = await guest.newPage();
    const response = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 });
    if (!response?.ok()) throw new Error('Public article could not be loaded anonymously.');
    const heading = page.locator('article h1').first();
    await heading.waitFor({ timeout: 30000 });
    if (canonical(await heading.innerText()) !== canonical(article.title)) throw new Error('Public title changed.');
    await page.getByText(article.footer, { exact: true }).waitFor({ state: 'visible', timeout: 30000 });
    const body = page.locator('article');
    const text = canonical(await body.innerText());
    for (const required of [article.footer, article.caption, 'Summary notes']) {
      if (!text.includes(canonical(required))) throw new Error(`Public article is missing: ${required}`);
    }

    if (text.includes('Member-only story')) throw new Error('The published article is not free-public.');
    const description = await page.locator('meta[property="og:description"]').getAttribute('content');
    if (!description || /AI-generated content|This article was generated|AI-assisted illustration/i.test(description)) {
      throw new Error('Public preview incorrectly uses an AI-disclosure label.');
    }
    const image = body.getByRole('img', { name: article.illustration.alt, exact: true });
    await image.waitFor({ state: 'visible' });
    await image.scrollIntoViewIfNeeded();
    await page.waitForFunction(alt => [...document.querySelectorAll('article img')]
      .some(image => image.alt === alt && image.complete && image.naturalWidth > 0),
    article.illustration.alt, { timeout: 30000 });
    if (!await image.evaluate(image => image.naturalWidth > 0)
        || !await body.locator(`a[href*="/@${article.username}"]`).count()) {
      throw new Error('Public illustration or author identity could not be verified.');
    }
    return { id: parsed.pathname.match(/-([a-f0-9]+)$/)?.[1], url: parsed.origin + parsed.pathname,
      publishStatus: 'public', anonymous_verified: true };
  } finally {
    await guest.close();
  }
}

export function metricValue(value) {
  const match = canonical(value).replaceAll(',', '').match(/^(\d+(?:\.\d+)?)([KM])?$/i);
  if (!match) return null;
  return Number(match[1]) * ({ K: 1000, M: 1000000 }[match[2]?.toUpperCase()] ?? 1);
}

export async function collectEngagement(page) {
  await page.goto('https://medium.com/me/stats', { waitUntil: 'domcontentloaded', timeout: 30000 });
  const table = page.getByRole('table');
  await table.waitFor({ state: 'visible', timeout: 30000 });
  const headers = await table.locator('thead th').allTextContents();
  if (headers.map(canonical).join('|') !== 'Published|Story|Presentations|Views|Reads') {
    throw new Error('Medium statistics columns changed; metrics were not guessed.');
  }
  const rows = await table.locator('tbody tr').evaluateAll(rows => rows.slice(0, 10).map(row => {
    const cells = [...row.querySelectorAll('td')];
    return { title: cells[1]?.querySelector('h2')?.textContent,
      url: [...row.querySelectorAll('a')].find(link => link.textContent === 'View story')?.href?.split('?')[0],
      published: cells[1]?.innerText.match(/[A-Z][a-z]{2} \d{1,2}, \d{4}/)?.[0],
      values: cells.slice(2).map(cell => cell.innerText) };
  }));
  return { sampled_at: new Date().toISOString(), source: 'Medium authenticated Stats UI',
    scope: 'Lifetime counts for up to 10 most recent stories; Medium updates hourly.',
    comparability: 'Not age-normalized. Missing values are null, not zero. Small samples are not popularity evidence.',
    stories: rows.map(row => ({ title: row.title, url: row.url, published_label: row.published,
      presentations: metricValue(row.values[0]), views: metricValue(row.values[1]),
      reads: metricValue(row.values[2]) })) };
}
