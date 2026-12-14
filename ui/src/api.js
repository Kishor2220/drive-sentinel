export async function request(path, body) {
  const options = body === undefined ? {} : {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
  };
  const response = await fetch(path, {...options, cache: 'no-store', signal: AbortSignal.timeout(path === '/api/readiness' || path.startsWith('/api/report/') ? 30000 : 5000)});
  const data = await response.json().catch(() => null);
  if (response.status === 401 && typeof window !== 'undefined') window.dispatchEvent(new Event('examiner-expired'));
  if (!response.ok || !data) throw Error(typeof data?.detail === 'string' ? data.detail : 'Local backend unavailable. Check the server and try again.');
  return data;
}
export function elapsed(ms = 0) {
  const s = Math.max(0, Math.floor(ms / 1000));
  return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(n => String(n).padStart(2, '0')).join(':');
}
export function point(ms = 0) {
  return `${elapsed(ms)}.${String(Math.max(0, Math.floor(ms)) % 1000).padStart(3, '0')}`;
}
export function localTime(iso, fractional = false) {
  const date = new Date(iso || NaN);
  return Number.isNaN(date.valueOf()) ? 'Not available' : date.toLocaleString(undefined, fractional ? {year:'numeric', month:'numeric', day:'numeric', hour:'numeric', minute:'numeric', second:'numeric', fractionalSecondDigits:3} : undefined);
}
export function mediaPath(value) {
  // Only display same-origin API media, never load untrusted external resources.
  return typeof value === 'string' && /^\/api\/[a-z0-9/_.?=&%-]+$/i.test(value)
    && !value.split(/[/?]/).some(part => part === '..' || /%2e|%2f/i.test(part)) ? value : null;
}
