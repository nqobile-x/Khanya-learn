// Runs Python in a separate worker that has no access to the page and can only load Python itself.

const LOAD_LIMIT = 240_000;
const RUN_LIMIT = 12_000;
const WORKER = '/static/js/python-worker.mjs';

const policy = window.trustedTypes?.createPolicy('khanya', {
  createScriptURL(address) {
    if (address !== WORKER) throw new TypeError('Unexpected script');
    return address;
  },
});

let worker = null, harness = null, count = 0;

export async function runPython({ base, code, tests = null, packages = [] }, onProgress) {
  harness ??= await fetch('/static/py/challenge_harness.py').then(r => r.ok ? r.text() : Promise.reject(new Error("Python couldn't load. Check your connection and try again.")));
  worker ??= new Worker(policy ? policy.createScriptURL(WORKER) : WORKER, { type: 'module' });
  const current = worker, id = ++count;
  return new Promise((resolve, reject) => {
    let timer;
    const stop = message => {
      clearTimeout(timer);
      current.terminate(); // the only sure way to end a loop that never finishes
      if (worker === current) worker = null;
      reject(new Error(message));
    };
    const allow = (ms, message) => { clearTimeout(timer); timer = setTimeout(stop, ms, message); };
    allow(LOAD_LIMIT, 'Python took too long to download. Check your connection and try again.');
    current.onerror = () => stop("Python couldn't start in this browser. Update your browser, or try another one.");
    current.onmessage = ({ data }) => {
      if (data.id !== id) return;
      if (data.type === 'progress') onProgress(data.text);
      else if (data.type === 'running') { onProgress('Running your code…'); allow(RUN_LIMIT, 'Your code ran for 12 seconds without finishing, so it was stopped. Look for a loop that never ends.'); }
      else if (data.type === 'result') { clearTimeout(timer); resolve(data.result); }
      else stop(data.message);
    };
    current.postMessage({ id, base: new URL(base, location.origin).href, harness, code, tests, packages });
  });
}
