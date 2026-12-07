const API_BASE = import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/api` : '/api';

const post = (body) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

async function send(path, options) {
  try {
    return await fetch(`${API_BASE}/automation/${path}`, options);
  } catch {
    throw new Error('Cannot reach the app server. Check that it is running and that you are online.');
  }
}

function failure(res, data) {
  if (typeof data?.detail === 'string') return new Error(data.detail);
  if (res.status >= 500) return new Error(`The app server is not responding (HTTP ${res.status}).`);
  return new Error(`The app server rejected the request (HTTP ${res.status}).`);
}

async function request(path, body) {
  const res = await send(path, body && post(body));
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw failure(res, data);
  return data;
}

export const getFormStructures = () => request('form-structures');
export const getHistory = () => request('history');
export const generatePayload = (body) => request('hirec-generate', body);
export const validateJson = (body) => request('validate-json', body);
export const saveJson = (body) => request('save-json', body);

const LOST = 'Lost the connection to the app server. The run may still be going: watch Run history for the outcome, and check the draft on Hirec.';

/** Runs the automation and reports each server-sent event. Resolves with the final result. */
export async function fillFormStream(body, onEvent) {
  const res = await send('hirec-fill-stream', post(body));
  if (!res.ok) throw failure(res, await res.json().catch(() => null));

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  for (;;) {
    const { done, value } = await reader.read().catch(() => { throw new Error(LOST); });
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop();

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      const event = JSON.parse(line.slice(6));
      if (event.type === 'done') return event.result;
      onEvent(event);
    }
  }
  throw new Error(LOST);
}
