// Runs every Python challenge in the same Python that learners' browsers use. Called by test_in_browser_python.py.
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';

const [folder, harness, file] = process.argv.slice(2);
const { loadPyodide } = await import(pathToFileURL(`${folder}/pyodide.mjs`).href);
const python = await loadPyodide({ indexURL: folder });
python.runPython(await readFile(harness, 'utf8'));
const problems = [];
const run = (code, tests) => {
  python.globals.set('_code', code);
  python.globals.set('_tests', tests);
  return python.runPython('run_challenge(_code, _tests)').toJs({ dict_converter: Object.fromEntries });
};
for (const c of JSON.parse(await readFile(file, 'utf8'))) {
  if (c.packages) await python.loadPackage(c.packages, { messageCallback() {} });
  const solved = run(c.solution, c.tests);
  if (!solved.passed) problems.push(`${c.id}: the solution fails: ${JSON.stringify(solved)}`);
  if (run(c.starter, c.tests).passed) problems.push(`${c.id}: the starter passes`);
}
for (const [code, expected] of [['print(6 * 7)', '42'], ['def f():\n    return 1 / 0\nf()', 'line 2']]) {
  python.globals.set('_code', code);
  const shown = JSON.stringify(python.runPython('run_code(_code)').toJs({ dict_converter: Object.fromEntries }));
  if (!shown.includes(expected)) problems.push(`run_code: expected ${expected} in ${shown}`);
}
console.log(problems.join('\n') || 'ok');
process.exit(problems.length ? 1 : 0);
