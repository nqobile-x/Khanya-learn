// Learner code runs here. The server gives this file its own rules (see WORKER_PATH in security.py):
// it can fetch Python's own files and nothing else, so pasted code can't act as the learner or send data out.

let python = null;

self.onmessage = async ({ data }) => {
  const { id, base, harness, code, tests, packages } = data;
  const say = (type, more) => self.postMessage({ id, type, ...more });
  try {
    if (!python) {
      say('progress', { text: 'Getting Python ready. The first time takes a while, then it stays on your device.' });
      const { loadPyodide } = await import(`${base}pyodide.mjs`);
      python = await loadPyodide({ indexURL: base });
      python.runPython(harness);
    }
    if (packages.length) {
      say('progress', { text: `Getting ${packages.join(' and ')} ready…` });
      await python.loadPackage(packages, { messageCallback() {}, errorCallback() {} });
    }
    python.globals.set('_code', code);
    python.globals.set('_tests', tests ?? '');
    say('running');
    const answer = python.runPython(tests === null ? 'run_code(_code)' : 'run_challenge(_code, _tests)');
    const result = answer.toJs({ dict_converter: Object.fromEntries, create_pyproxies: false });
    answer.destroy();
    say('result', { result });
  } catch (error) {
    const last = String(error?.message ?? error).trim().split('\n').pop();
    say('error', { message: python ? last : "Python couldn't load. Check your connection and try again." });
  }
};
