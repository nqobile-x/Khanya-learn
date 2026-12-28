// Calls to our own server.

async function send(path, body) {
  let response;
  try {
    response = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  } catch {
    throw new Error("We can't reach the site right now. Your code is still here, so check your connection and try again.");
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new Error(typeof problem.detail === 'string' ? problem.detail : 'Something went wrong. Try again in a moment.');
  }
  return response;
}

export const post = async (path, body) => (await send(path, body)).json();

/** Calls onEvent for each piece of the tutor's answer as it arrives. */
export async function stream(path, body, onEvent) {
  const response = await send(path, body);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let waiting = '';
  for (;;) {
    let chunk;
    try { chunk = await reader.read(); } catch { throw new Error('The connection dropped, so this answer may be incomplete.'); }
    if (chunk.done) return;
    waiting += chunk.value;
    const parts = waiting.split('\n\n');
    waiting = parts.pop();
    for (const part of parts) if (part.startsWith('data: ')) onEvent(JSON.parse(part.slice(6)));
  }
}
