import assert from 'node:assert/strict';
import test from 'node:test';
import { IMAGE_ANCHOR, renderArticle } from './medium_browser.mjs';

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
