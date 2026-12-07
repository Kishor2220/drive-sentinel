import {test} from 'node:test';
import assert from 'node:assert/strict';
import {availablePage, consolePages, controlsDisabled, messageForError} from './console.js';

test('navigation exposes each command center page and rejects unknown routes', () => {
  assert.deepEqual(consolePages, ['Overview', 'Live Monitoring', 'Candidates', 'Test Sessions', 'Evidence & Alerts', 'Reports', 'System Health', 'Settings']);
  assert.equal(availablePage('Reports'), 'Reports');
  assert.equal(availablePage('outside'), 'Overview');
});

test('session controls stay disabled during a disconnect or pending request', () => {
  assert.equal(controlsDisabled('Live', false), false);
  assert.equal(controlsDisabled('Reconnecting', false), true);
  assert.equal(controlsDisabled('Live', true), true);
});

test('API errors retain a useful local message with a safe fallback', () => {
  assert.equal(messageForError(new Error('Camera source is not private.')), 'Camera source is not private.');
  assert.equal(messageForError(null), 'A local operation could not be completed.');
});
