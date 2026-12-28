// Builds elements from text. Nothing in this app turns a string into HTML, so answers can't inject any.

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === false || value === null || value === undefined) continue;
    if (name === 'class') node.className = value;
    else node.setAttribute(name, value === true ? '' : value);
  }
  node.append(...children.flat().filter(child => child !== null && child !== undefined));
  return node;
}

// Links are only made for documentation sites the built-in guidance points to. Anything else stays plain text.
const DOC_HOSTS = new Set([
  'docs.python.org', 'realpython.com', 'docs.oracle.com', 'www.baeldung.com', 'spring.io', 'docs.spring.io',
  'pandas.pydata.org', 'scikit-learn.org', 'www.khanacademy.org', 'dev.java', 'numpy.org', 'docs.pytest.org',
]);

function link(text) {
  const address = text.replace(/[.,;:)]+$/, '');
  try {
    const url = new URL(address);
    if (url.protocol === 'https:' && DOC_HOSTS.has(url.host)) {
      return [el('a', { href: url.href, rel: 'noreferrer', target: '_blank' }, url.host + url.pathname), text.slice(address.length)];
    }
  } catch { /* not an address after all */ }
  return [text];
}

/** `code`, **bold** and documentation links inside one line of text. */
export function inline(text) {
  const out = [];
  const pattern = /`([^`\n]+)`|\*\*([^*\n]+)\*\*|(https:\/\/[^\s<>"'`]+)/g;
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    out.push(text.slice(last, match.index));
    if (match[1] !== undefined) out.push(el('code', {}, match[1]));
    else if (match[2] !== undefined) out.push(el('strong', {}, ...inline(match[2])));
    else out.push(...link(match[3]));
    last = match.index + match[0].length;
  }
  out.push(text.slice(last));
  return out.filter(Boolean);
}

/** The small part of Markdown that the tutor uses: headings, lists, code blocks and paragraphs. */
export function markdown(source) {
  const nodes = [];
  let list = null, paragraph = [], code = null;
  const endParagraph = () => { if (paragraph.length) nodes.push(el('p', {}, ...inline(paragraph.join(' ')))); paragraph = []; };
  const endList = () => { if (list) nodes.push(list); list = null; };
  for (const line of source.split('\n')) {
    if (code) {
      if (/^\s*```\s*$/.test(line)) { nodes.push(el('pre', { tabindex: '0' }, code.join('\n'))); code = null; } else code.push(line);
      continue;
    }
    if (/^\s*```/.test(line)) { endParagraph(); endList(); code = []; continue; }
    const heading = line.match(/^\s{0,3}#{1,6}\s+(.*?)\s*#*$/);
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);
    const number = line.match(/^\s*\d{1,3}[.)]\s+(.*)$/);
    if (heading) { endParagraph(); endList(); nodes.push(el('h3', {}, ...inline(heading[1]))); }
    else if (bullet || number) {
      endParagraph();
      const tag = bullet ? 'ul' : 'ol';
      if (list && list.localName !== tag) endList();
      list ??= el(tag);
      list.append(el('li', {}, ...inline((bullet ?? number)[1])));
    } else if (!line.trim()) { endParagraph(); endList(); }
    else if (list && /^\s{2,}/.test(line)) list.lastElementChild.append(' ', ...inline(line.trim()));
    else { endList(); paragraph.push(line.trim()); }
  }
  if (code) nodes.push(el('pre', { tabindex: '0' }, code.join('\n')));
  endParagraph(); endList();
  return nodes;
}
