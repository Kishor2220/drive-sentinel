export const consolePages = ['Overview', 'Live Monitoring', 'Candidates', 'Test Sessions', 'Evidence & Alerts', 'Reports', 'System Health', 'Settings'];

export function availablePage(value) {
  return consolePages.includes(value) ? value : 'Overview';
}

export function controlsDisabled(connection, busy) {
  return connection !== 'Live' || Boolean(busy);
}

export function messageForError(error) {
  const text = String(error?.message || '').trim();
  return text || 'A local operation could not be completed.';
}
