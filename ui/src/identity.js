export function identitySummary(identity) {
  const value = identity && typeof identity === 'object' ? identity : {};
  const state = String(value.state || 'not_configured').replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());
  const confirmed = value.confirmed === true ? 'Confirmed' : 'Pending';
  const consecutive = Number.isInteger(value.consecutive) ? value.consecutive : 0;
  const required = Number.isInteger(value.required) ? value.required : 0;
  const similarity = typeof value.similarity === 'number' ? value.similarity.toFixed(4) : 'Not measured';
  return {state, confirmed, consecutive, required, similarity, candidateId: value.candidate_id || null};
}

export function selectedCandidateLabel(identity, candidates = []) {
  const id = identity && typeof identity === 'object' ? identity.candidate_id : null;
  if (!id) return null;
  return candidates.find(candidate => candidate.id === id)?.display_name || String(id).slice(0, 12);
}
