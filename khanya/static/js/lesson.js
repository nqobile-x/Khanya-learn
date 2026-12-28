import { editor } from './editor.js';
import { runPython } from './python.js';
import { ask } from './tutor.js';

const bench = document.querySelector('.bench');
const { track, lesson, pyodide } = bench.dataset;
const box = document.getElementById('code');
const code = editor(box, `lesson:${lesson}`, box.defaultValue);
const status = document.getElementById('status');
const output = document.getElementById('output');
const answer = document.getElementById('answer');
const buttons = bench.querySelectorAll('.actions button');

async function busy(work) {
  buttons.forEach(b => { b.disabled = true; });
  try { await work(); } catch (error) { status.textContent = error.message; } finally { buttons.forEach(b => { b.disabled = false; }); }
}

document.getElementById('run')?.addEventListener('click', () => busy(async () => {
  const packages = /^\s*(?:import|from)\s+pandas\b/m.test(code.value) ? ['pandas'] : /^\s*(?:import|from)\s+numpy\b/m.test(code.value) ? ['numpy'] : [];
  const result = await runPython({ base: pyodide, code: code.value, packages }, text => { status.textContent = text; });
  status.textContent = result.ok ? (result.stdout ? 'It ran. This is what it printed:' : "It ran without errors, and it didn't print anything.") : 'Python stopped with an error.';
  output.textContent = [result.stdout.trimEnd(), result.error].filter(Boolean).join('\n\n');
  output.hidden = !output.textContent;
}));

for (const button of bench.querySelectorAll('[data-ask]')) {
  button.addEventListener('click', () => busy(() => ask(answer, status, {
    track, mode: button.dataset.ask, lesson_id: lesson, code: button.dataset.ask === 'teach' ? '' : code.value,
    question: document.getElementById('question').value,
  })));
}

document.getElementById('reset').addEventListener('click', () => { code.reset(); output.hidden = true; status.textContent = 'The starter code is back.'; });
