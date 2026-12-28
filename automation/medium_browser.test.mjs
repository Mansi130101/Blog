import assert from 'node:assert/strict';
import test, { after } from 'node:test';
import { fileURLToPath } from 'node:url';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright';
import {
  IMAGE_ANCHOR, assertIdentity, collectEngagement, configureSubmission, metricValue,
  prepareEditor, previewDescription, publishPrepared, renderArticle, verifyPublished,
} from './medium_browser.mjs';

const imageUrl = 'https://raw.githubusercontent.com/Mansi130101/Blog/main/posts/illustrations/example.png';

test('preserves headings, code, emphasis and bullet summaries while reserving an image upload', () => {
  const markdown = `*AI disclosure.*\n\n## Example\n\n\`\`\`text\nA = 0.6\n\`\`\`\n\n![Alt](${imageUrl})\n\n## Summary notes\n\n- One.\n- Two.\n- Three.\n\n*AI-generated content.*`;
  const { html } = renderArticle(markdown, imageUrl);
  assert.match(html, /<h2>Example<\/h2>/);
  assert.match(html, /<pre><code/);
  assert.match(html, /<em>AI-generated content\.<\/em>/);
  assert.match(html, /<ul>/);
  assert.match(html, new RegExp(`<p>${IMAGE_ANCHOR}</p>`));
  assert.doesNotMatch(html, /<img/);
});

test('rejects missing or unexpected images and executable markup', () => {
  for (const content of [
    'No image.', `![Wrong](https://other.example/image.png)`,
    `![Alt](${imageUrl})\n\n<svg onload="alert(1)"></svg>`,
    `![Alt](${imageUrl})\n\n[Bad](javascript:alert)`,
  ]) {
    assert.throws(() => renderArticle(content, imageUrl));
  }
});

test('preview uses the actual story rather than opening AI labels or the end note', () => {
  assert.equal(previewDescription('*This article was generated with AI assistance.*\n\n'
    + 'You pick up a banana. Is it ready to eat?\n\n*AI-generated content.*'),
  'You pick up a banana. Is it ready to eat?');
  assert.equal(previewDescription('A **concrete example** explains a difficult idea.'),
    'A concrete example explains a difficult idea.');
  assert.ok(previewDescription('A useful explanation '.repeat(20)).length <= 140);
  assert.throws(() => previewDescription('*AI-generated content.*'));
});

const article = {
  title: 'A clear example', username: 'test-author', footer: 'AI-generated content.',
  tags: ['Learning', 'Writing'], illustration: { alt: 'A question followed by an example' },
  caption: 'AI-assisted illustration: An illustrative explanation.',
  imagePath: fileURLToPath(new URL('../posts/illustrations/what-happens-inside-a-neural-network.png', import.meta.url)),
  ...renderArticle(`A small example makes an idea useful.\n\n## Start here\n\n![A diagram](${imageUrl})\n\n`
    + '*AI-assisted illustration: An illustrative explanation.*\n\n## Your turn\n\nWhat would you change?\n\n'
    + '## Summary notes\n\n- Ask.\n- Explain.\n- Check.\n\n*AI-generated content.*', imageUrl),
};

function editorHtml(username) {
  return `<!doctype html><meta charset="utf-8"><style>
    [data-testid=editorTitleParagraph],figcaption {min-height:35px;padding:8px}
    img {width:140px;height:85px}
    </style>
    <button data-action="open-userActions" onclick="document.querySelector('[role=menu]').hidden=false">Account</button>
    <div role="menu" hidden><a href="https://medium.com/@${username}">Profile</a></div>
    <button onclick="location.href='https://medium.com/p/abc123/submission'">Publish</button><span>Saved</span>
    <article><div role="textbox" contenteditable="true">
    <h3 data-testid="editorTitleParagraph">Title</h3><p data-testid="editorParagraphText">Tell your story\u2026</p>
    </div></article>
    <button onclick="document.querySelector('#add').hidden=false">Add an image, video, embed, or new part</button>
    <button id="add" hidden onclick="document.querySelector('#file').click()">Add an image</button>
    <input id="file" type="file" hidden>
    <button onclick="document.querySelector('#alt').hidden=false">Alt text</button>
    <section id="alt" hidden><h2>Alternative text</h2><input aria-label="Image alternative text">
    <button onclick="document.querySelector('figure img').alt=document.querySelector('#alt input').value;document.querySelector('#alt').hidden=true">Save</button></section>
    <script>
    const editor=document.querySelector('[role=textbox]');
    editor.addEventListener('paste',event=>{
      event.preventDefault();
      editor.innerHTML='<h3 data-testid="editorTitleParagraph"></h3>'+event.clipboardData.getData('text/html');
      editor.querySelectorAll('p').forEach(p=>p.className='graf--p');
    });
    document.addEventListener('keydown',e=>{if(e.key==='Escape')document.querySelector('[role=menu]').hidden=true;});
    document.querySelector('#file').addEventListener('change',()=>{
      const empty=[...editor.querySelectorAll('p')].find(p=>!p.textContent.trim());
      const figure=document.createElement('figure');
      figure.innerHTML='<img src="https://miro.medium.com/fixture.png" onclick="this.nextElementSibling.hidden=false"><figcaption contenteditable="true" hidden></figcaption>';
      empty.replaceWith(figure);
    });
    </script>`;
}

function submissionHtml() {
  return `<!doctype html>
    <input aria-label="Story preview title" value="${article.title}">
    <input aria-label="Story preview subtitle">
    <input type="checkbox" checked aria-label="Notify your subscribers">
    <input role="combobox" aria-label="Add a topic..."><div role="listbox"></div>
    <button onclick="location.href='https://medium.com/@test-author/a-clear-example-abc123'">Publish</button>
    <script>
    window.selected=[];
    const combo=document.querySelector('[role=combobox]');
    const list=document.querySelector('[role=listbox]');
    combo.addEventListener('input',()=>{
      list.replaceChildren();
      for(const suffix of [' applications','']) {
        const option=document.createElement('div');
        option.setAttribute('role','option');option.textContent=combo.value+suffix+' (123)';
        option.onclick=()=>{window.selected.push(option.textContent);list.replaceChildren();combo.value='';
          combo.setAttribute('aria-label','Add more topics...');};
        list.append(option);
      }
    });
    </script>`;
}

let fixtureBrowser;
after(async () => { await fixtureBrowser?.close(); });

async function fixture(t, username = article.username) {
  const browser = fixtureBrowser ??= await chromium.launch(process.platform === 'win32' ? { channel: 'msedge' } : {});
  const context = await browser.newContext();
  t.after(() => context.close());
  const publications = [];
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname === 'miro.medium.com') {
      await route.fulfill({ contentType: 'image/png',
        body: await readFile(article.imagePath) });
      return;
    }
    let body = editorHtml(username);
    if (url.pathname.endsWith('/submission')) body = submissionHtml();
    if (url.pathname.startsWith('/@')) {
      publications.push(url.pathname);
      body = `<meta property="og:description" content="A small example makes an idea useful.">
        <article><h1>${article.title}</h1><a href="https://medium.com/@test-author">Author</a>
        <figure><img src="https://miro.medium.com/fixture.png" alt="${article.illustration.alt}">
        <figcaption>${article.caption}</figcaption></figure><h2>Summary notes</h2><p>${article.footer}</p></article>`;
    }
    if (url.pathname === '/me/stats') {
      body = '<table><thead><tr><th>Published</th><th>Story</th><th>Presentations</th><th>Views</th><th>Reads</th></tr></thead>'
        + '<tbody><tr><td>Dec 2026</td><td><h2>New article</h2>Dec 28, 2026'
        + '<a href="https://medium.com/@test-author/new-abc123">View story</a></td><td>-</td><td>0</td><td>0</td></tr></tbody></table>';
    }
    await route.fulfill({ contentType: 'text/html', body });
  });
  const page = await context.newPage();
  page.setDefaultTimeout(5000);
  return { browser, context, page, publications };
}

test('real browser fixture preserves the editor, upload, alt text, native caption and summary', async t => {
  const { page } = await fixture(t);
  await page.goto('https://medium.com/new-story');
  await assertIdentity(page, article.username);
  await prepareEditor(page, article);
  await configureSubmission(page, article);
  assert.equal(await page.getByRole('textbox', { name: 'Story preview subtitle' }).inputValue(), article.preview);
  assert.equal(await page.getByRole('checkbox').isChecked(), false);
  assert.deepEqual(await page.evaluate(() => window.selected), ['Learning (123)', 'Writing (123)']);
});

test('wrong account and changed publication claim prevent the final click', async t => {
  const { page, publications } = await fixture(t, 'wrong-account');
  await page.goto('https://medium.com/new-story');
  await assert.rejects(assertIdentity(page, article.username), /Wrong Medium account/);
  await page.goto('https://medium.com/p/abc123/submission');
  await assert.rejects(publishPrepared(page, { ...article, draftUrl: 'https://medium.com/p/abc123/edit' },
    async () => {}), /Wrong Medium account/);
  assert.equal(publications.length, 0);
});

test('publication guard fails closed and a successful final click is never repeated', async t => {
  const { page, publications } = await fixture(t);
  await page.goto('https://medium.com/p/abc123/submission');
  await page.getByRole('checkbox').uncheck();
  const prepared = { ...article, draftUrl: 'https://medium.com/p/abc123/edit' };
  await assert.rejects(publishPrepared(page, prepared, async () => { throw new Error('Push rejected'); }),
    /Push rejected/);
  assert.equal(publications.length, 0);
  let claims = 0;
  const url = await publishPrepared(page, prepared, async () => { claims++; });
  assert.match(url, /a-clear-example-abc123$/);
  await assert.rejects(publishPrepared(page, prepared, async () => { claims++; }), /Not on the claimed/);
  assert.equal(claims, 1);
  assert.equal(publications.length, 1);
});

test('anonymous public verification checks author, preview, footer and the actual image', async t => {
  const { context } = await fixture(t);
  const result = await verifyPublished({ newContext: async () => context },
    'https://medium.com/@test-author/a-clear-example-abc123', article);
  assert.equal(result.anonymous_verified, true);
  assert.equal(result.id, 'abc123');
});

test('statistics fixture preserves unavailable values instead of inventing zeros', async t => {
  const { page } = await fixture(t);
  const metrics = await collectEngagement(page);
  assert.equal(metrics.stories[0].presentations, null);
  assert.equal(metrics.stories[0].views, 0);
  assert.equal(metricValue('1.2K'), 1200);
  assert.equal(metricValue('Unavailable'), null);
});
