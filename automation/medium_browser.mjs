import { Marked, Renderer } from 'marked';

export const IMAGE_ANCHOR = 'BLOG_ILLUSTRATION_ANCHOR';

export function renderArticle(content, imageUrl) {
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
  return { html, text: content.replace(/!\[[^\]\n]*\]\([^)]+\)/, IMAGE_ANCHOR) };
}
