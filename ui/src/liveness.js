export function livenessSummary(value) {
  const status = value && typeof value === 'object' ? value : {};
  const state = String(status.state || 'not_started').replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());
  const seconds = Math.max(0, Number.isFinite(status.remaining_s) ? Math.ceil(status.remaining_s) : 0);
  return {
    state,
    instruction: status.challenge_text || 'Start a challenge to receive an instruction.',
    countdown: `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`,
    progress: Math.round(Math.max(0, Math.min(1, Number(status.progress) || 0)) * 100),
    face: status.face_detected === true ? 'Face detected' : 'No face detected',
    camera: status.camera_available === true ? 'Driver camera available' : 'Driver camera unavailable',
    fps: Number.isFinite(status.landmark_fps) ? status.landmark_fps.toFixed(1) : '0.0',
    stage: status.response_stage ? String(status.response_stage).replaceAll('_', ' ') : 'waiting',
  };
}
