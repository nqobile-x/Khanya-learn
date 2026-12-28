import { stream } from './api.js';
import { el, inline, markdown } from './dom.js';

const WORDS = { error: 'Fix', warning: 'Check', tip: 'Tip' };

/** Asks the tutor and writes the answer into `box` as it arrives. */
export async function ask(box, status, body) {
  const checks = el('div'), notices = el('div'), answer = el('div');
  box.replaceChildren(checks, notices, answer);
  box.hidden = false;
  box.setAttribute('aria-busy', 'true');
  status.textContent = 'The tutor is answering…';
  let text = '', drawing = false;
  const draw = () => { drawing = false; answer.replaceChildren(...markdown(text)); };
  try {
    await stream('/tutor', body, event => {
      if (event.type === 'checks') {
        checks.replaceChildren(el('h3', {}, 'What the checks found'),
          el('ul', {}, ...event.items.map(i => el('li', {}, el('strong', {}, `${WORDS[i.severity] ?? 'Note'}: `), ...inline(i.message)))));
      } else if (event.type === 'notice') notices.append(el('p', { class: 'notice' }, event.text));
      else if (event.type === 'token') {
        text += event.text;
        if (!drawing) { drawing = true; requestAnimationFrame(draw); }
      }
    });
    status.textContent = 'Done.';
  } catch (error) {
    status.textContent = error.message;
  } finally {
    draw();
    box.removeAttribute('aria-busy');
  }
}
