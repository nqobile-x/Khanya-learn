import { post } from './api.js';
import { el, inline } from './dom.js';
import { editor } from './editor.js';
import { runPython } from './python.js';

const data = JSON.parse(document.getElementById('data').textContent);
const form = document.getElementById('challenge');
const status = document.getElementById('status');
const result = document.getElementById('result');
const check = document.getElementById('check');
const box = document.getElementById('code');
const code = box ? editor(box, `challenge:${data.set ?? ''}:${data.id}`, data.starter) : null;
let hints = 0;

// ── answering ────────────────────────────────────────────────────────────────

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (check.disabled) return;
  check.disabled = true;
  status.textContent = '';
  try {
    await (data.type === 'mcq' ? answerQuestion() : data.graded === 'browser' ? answerPython() : answerJava());
    result.focus();
  } catch (error) {
    status.textContent = error.message;
  } finally {
    check.disabled = false;
  }
});

const submit = more => post('/practice/attempts', { challenge_id: data.id, set_id: data.set, hints, ...more });

async function answerQuestion() {
  const picked = form.querySelector('input[name="choice"]:checked');
  if (!picked) throw new Error('Choose an answer first.');
  const reply = await submit({ choice: Number(picked.value) });
  if (reply.held_back) show(title(null, 'Saved'), el('p', {}, "You'll see the answer when the interview ends."));
  else show(title(reply.passed, reply.passed ? 'Right' : 'Not quite'), el('p', {}, ...inline(reply.explanation)));
}

async function answerPython() {
  if (code.unchanged) throw new Error("You haven't changed the starter code yet.");
  if (!data.pythonReady) throw new Error("Python isn't installed on this site yet. Whoever runs it needs to run: python -m khanya get-python");
  const run = await runPython({ base: data.pyodide, code: code.value, tests: data.tests, packages: data.packages ?? [] }, text => { status.textContent = text; });
  const passed = run.results.filter(r => r.passed).length;
  const total = run.results.length || 1;
  // Show the result first: a dropped connection shouldn't hide what already ran on this device.
  const heading = !run.ok ? title(false, "Your code didn't run") : title(run.passed, run.passed ? `All ${total} tests passed` : `${passed} of ${total} tests passed`);
  show(heading,
    run.error && el('pre', { tabindex: '0' }, run.error),
    list(run.results.map(r => [r.passed, r.name, r.message])),
    run.stdout && el('p', { class: 'hint' }, 'What your code printed'), run.stdout && el('pre', { tabindex: '0' }, run.stdout));
  status.textContent = '';
  await submit({ tests_passed: passed, tests_total: total });
}

async function answerJava() {
  const reply = await submit({ code: code.value });
  const good = reply.checks.filter(c => c.ok).length;
  show(title(reply.passed, reply.passed ? 'All checks passed' : `${good} of ${reply.checks.length} checks passed`),
    list(reply.checks.map(c => [c.ok, c.description, c.message])),
    reply.notes.length > 0 && el('p', {}, el('strong', {}, 'Also worth a look')),
    reply.notes.length > 0 && el('ul', {}, ...reply.notes.map(n => el('li', {}, ...inline(n.message)))),
    reply.explanation && el('p', {}, ...inline(reply.explanation)));
}

// ── showing ──────────────────────────────────────────────────────────────────

const show = (...nodes) => result.replaceChildren(...nodes.filter(Boolean));
const title = (passed, text) => el('h2', { class: passed === null ? null : passed ? 'pass' : 'miss' }, text);
const list = rows => rows.length ? el('ul', { class: 'checks' }, ...rows.map(([ok, name, why]) =>
  el('li', {}, el('span', { class: `mark-word ${ok ? 'yes' : 'no'}` }, ok ? 'Pass' : 'Not yet'), el('span', {}, ...inline(name)), !ok && why ? el('small', {}, ...inline(why)) : null))) : null;

// ── help ─────────────────────────────────────────────────────────────────────

const hintButton = document.getElementById('hint');
hintButton?.addEventListener('click', () => {
  document.getElementById('hints').append(el('p', {}, ...inline(data.hints[hints])));
  hints += 1;
  hintButton.textContent = 'Another hint';
  hintButton.disabled = hints >= data.hints.length;
});

const solutionButton = document.getElementById('solution');
let sure = false;
solutionButton?.addEventListener('click', async () => {
  if (!sure) {
    sure = true;
    solutionButton.textContent = 'Yes, show it';
    status.textContent = 'If you look before you solve it, it counts as a miss and comes back in a quiz. Show it anyway?';
    return;
  }
  solutionButton.disabled = true;
  try {
    const reply = await post('/practice/solution', { challenge_id: data.id, set_id: data.set });
    status.textContent = '';
    show(title(null, 'Solution'), reply.options && el('p', {}, 'The answer is ', el('strong', {}, ...inline(reply.options[reply.correct_index])), '.'),
      el('p', {}, ...inline(reply.explanation)), reply.solution && el('pre', { tabindex: '0' }, reply.solution));
    result.focus();
  } catch (error) {
    status.textContent = error.message;
    solutionButton.disabled = false;
  }
});

// ── the interview clock ──────────────────────────────────────────────────────

if (data.endsAt) {
  const clock = document.getElementById('clock');
  const ends = Date.parse(data.endsAt);
  const tick = () => {
    const left = Math.max(0, Math.ceil((ends - Date.now()) / 1000));
    clock.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
    clock.parentElement.classList.toggle('short', left <= 120);
    if (left === 0) { clearInterval(timer); location.assign(`/sets/${data.set}`); }
  };
  const timer = setInterval(tick, 1000);
  tick();
}
