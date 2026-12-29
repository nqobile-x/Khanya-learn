// The study helper's conversation. It lives in this page only: the last few turns go along with each question.

import { stream } from './api.js';
import { el, markdown } from './dom.js';

const KEPT = 8, LONGEST = 4000;
const log = document.getElementById('log');
const status = document.getElementById('status');
const form = document.getElementById('ask');
const box = document.getElementById('message');
const starters = document.getElementById('starters');
const before = [];

function action(item) {
  if (item.url) return el('a', { class: 'button quiet', href: item.url }, item.label);
  const fields = Object.entries(item.fields).map(([name, value]) => el('input', { type: 'hidden', name, value }));
  return el('form', { method: 'post', action: item.post }, ...fields, el('button', {}, item.label));
}

async function ask(message) {
  const buttons = [...form.querySelectorAll('button'), ...starters.querySelectorAll('button')];
  const answer = el('div', { class: 'said helper' });
  const mine = el('div', { class: 'said me' }, message);
  log.append(mine);
  buttons.forEach(b => { b.disabled = true; });
  status.textContent = 'Looking at your work…';
  let text = '';
  try {
    await stream('/study/ask', { message, before: before.slice(-KEPT) }, event => {
      if (event.type === 'notice') answer.append(el('p', { class: 'notice' }, event.text));
      else if (event.type === 'token') { text += event.text; answer.append(...markdown(event.text)); }
      else if (event.type === 'actions' && event.items.length) answer.append(el('div', { class: 'actions' }, ...event.items.map(action)));
    });
    status.textContent = '';
    log.append(answer);  // added once it's whole, so a screen reader reads it once
    if (text) before.push({ role: 'user', content: message }, { role: 'assistant', content: text.slice(0, LONGEST) });
    box.value = '';
    starters.hidden = true;
    mine.scrollIntoView({ block: 'start' });
  } catch (error) {
    mine.remove();
    box.value = message;  // nothing typed is lost
    status.textContent = error.message;
  } finally {
    buttons.forEach(b => { b.disabled = false; });
    box.focus({ preventScroll: true });
  }
}

form.addEventListener('submit', event => {
  event.preventDefault();
  const message = box.value.trim();
  if (message) ask(message);
});
box.addEventListener('keydown', event => {
  // Safari ends a composed word before this event, so it needs the old key code as well.
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) { event.preventDefault(); form.requestSubmit(); }
});
for (const button of starters.querySelectorAll('button')) button.addEventListener('click', () => ask(button.textContent));
