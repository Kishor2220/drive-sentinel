import {test} from 'node:test';
import assert from 'node:assert/strict';
import {elapsed, point, mediaPath} from './api.js';

test('common clock and event timeline format elapsed times', () => {
  assert.equal(elapsed(3661002), '01:01:01');
  assert.equal(elapsed(-1000), '00:00:00');
  assert.equal(point(60123), '00:01:00.123');
});
test('media endpoints stay in the same-origin API namespace', () => {
  assert.equal(mediaPath('/api/camera/driver/stream'), '/api/camera/driver/stream');
  for (const value of ['//example.com/feed','/api/../feed','/api/%2e%2e/feed','/api/%2Foutside',null]) assert.equal(mediaPath(value), null);
});
