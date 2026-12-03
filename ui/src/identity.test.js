import {test} from 'node:test';
import assert from 'node:assert/strict';
import {identitySummary, selectedCandidateLabel} from './identity.js';

test('identity summary renders state fields rather than an object coercion', () => {
  assert.deepEqual(identitySummary({state: 'matched', confirmed: true, similarity: .98765, consecutive: 3, required: 3}), {
    state: 'Matched', confirmed: 'Confirmed', similarity: '0.9877', consecutive: 3, required: 3, candidateId: null,
  });
});

test('identity summary represents pending and unavailable measurements clearly', () => {
  const result = identitySummary({state: 'driver_camera_unavailable', confirmed: false, consecutive: 0, required: 3});
  assert.equal(result.state, 'Driver camera unavailable');
  assert.equal(result.confirmed, 'Pending');
  assert.equal(result.similarity, 'Not measured');
});

test('selected candidate display uses the local candidate name and clears without an id', () => {
  assert.equal(selectedCandidateLabel({candidate_id: 'candidate-123456789'}, [{id: 'candidate-123456789', display_name: 'Asha'}]), 'Asha');
  assert.equal(selectedCandidateLabel({state: 'selected_candidate_deleted'}, []), null);
});
