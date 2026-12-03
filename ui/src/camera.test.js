import {test} from 'node:test';
import assert from 'node:assert/strict';
import {basisLabel, decodeAge, eventEvidence, ms} from './camera.js';

test('decode lag requires a valid laptop receipt time and never reports negative lag', () => {
  assert.equal(decodeAge('1050.5', 1100), 49.5);
  for (const receipt of [null, '', 'bad', '1200']) assert.equal(decodeAge(receipt, 1100), null);
  assert.equal(ms(null), 'Not measured');
  assert.equal(basisLabel('receipt_only'), 'Laptop receipt time only');
});
test('only valid local, linked, available evidence becomes an image', () => {
  const url = '/api/evidence/example';
  const items = eventEvidence({evidence:[
    {camera:'driver', status:'matched', url},
    {camera:'cabin', status:'missing', url},
    {camera:'cabin', status:'approximate', url:'https://outside.test/photo'},
    {camera:'constructor', status:'matched', url},
  ]});
  assert.deepEqual(items.map(({image}) => image), [url, null, null]);
  assert.equal(eventEvidence({}).length, 0);
});
