import {test} from 'node:test';
import assert from 'node:assert/strict';
import {livenessSummary} from './liveness.js';

test('liveness summary exposes an instruction, countdown, and diagnostics', () => {
  assert.deepEqual(livenessSummary({state: 'awaiting_response', challenge_text: 'Blink your eyes', remaining_s: 19.2, progress: .7, face_detected: true, camera_available: true, landmark_fps: 11.25, response_stage: 'await_reopen'}), {
    state: 'Awaiting response', instruction: 'Blink your eyes', countdown: '00:20', progress: 70,
    face: 'Face detected', camera: 'Driver camera available', fps: '11.3', stage: 'await reopen',
  });
});

test('liveness summary makes missing camera and an idle challenge explicit', () => {
  const result = livenessSummary({state: 'not_started', camera_available: false});
  assert.equal(result.instruction, 'Start a challenge to receive an instruction.');
  assert.equal(result.camera, 'Driver camera unavailable');
  assert.equal(result.countdown, '00:00');
});
