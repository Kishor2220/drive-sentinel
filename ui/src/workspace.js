export const titleCase = (value) =>
  String(value ?? "Unavailable")
    .replaceAll("_", " ")
    .replace(/^./, (c) => c.toUpperCase());
export const shortId = (value) => String(value || "").slice(0, 10);
export function category(kind = "") {
  if (kind === "cabin_replay_saved") return "Camera evidence";
  if (kind.includes("pedal")) return "Simulated pedal";
  if (kind.includes("identity")) return "Identity";
  if (kind.includes("liveness")) return "Liveness";
  if (kind.includes("intervention") || kind.startsWith("cabin_zone"))
    return "Cabin zone";
  if (kind.includes("presentation")) return "Anti-spoofing";
  if (kind.includes("evidence") || kind.includes("camera"))
    return "Camera evidence";
  return "Session";
}
export function cabinSummary(p) {
  if (p?.reason === "brief_reach") return "Brief reach · review · " + (p.review_zones || []).join(", ");
  const reaches = p?.instructor_zones || [];
  const unknown = p?.review_zones || [];
  const labels = [];
  if (reaches.length) labels.push("Possible instructor reach · " + reaches.join(", "));
  if (unknown.length) labels.push("Seat unknown, review · " + unknown.join(", "));
  if (labels.length) return labels.join(" / ");
  if (p?.reason === "no_visible_hands") return "No hands visible · Uncertain";
  if (p?.reason === "driver_zone_only") return "Driver seat estimate · " + p.zone;
  if (p?.reason === "no_zone_entry") return "No visible hand in a control zone";
  return titleCase(p?.state) + (p?.zone ? " · " + p.zone : "");
}

export function describe(event) {
  const p = event.payload || {};
  if (event.kind === "cabin_replay_saved") return "More frames for incident #" + p.incident_seq;
  if (event.kind === "cabin_zone_state_changed" && p.state) return cabinSummary(p);
  return p.state
    ? titleCase(p.state) + (p.zone ? " · " + p.zone : "")
    : titleCase(event.kind) + (p.pedal ? " · " + p.pedal : "");
}
export function verificationDeadline(snapshot, received = Date.now()) {
  if (
    !snapshot?.verification?.fully_verified ||
    snapshot.session?.status !== "running"
  )
    return 0;
  const s = snapshot.snapshot_monotonic,
    v = snapshot.verification,
    p = snapshot.presentation_attack,
    i = snapshot.identity;
  if (
    !Number.isFinite(s) ||
    !Number.isFinite(v.expires_in_s) ||
    !Number.isFinite(p?.observed_at) ||
    !Number.isFinite(i?.observed_at)
  )
    return 0;
  const origin = Math.min(received, Date.parse(snapshot.clock_at));
  return (
    origin +
    1000 *
      Math.min(v.expires_in_s, 2 - (s - p.observed_at), 5 - (s - i.observed_at))
  );
}
export function sameFrame(overlay, frame) {
  return (
    !!overlay &&
    !!frame &&
    overlay.frame_seq != null &&
    String(overlay.frame_seq) === frame.seq &&
    Math.abs(Date.parse(overlay.receipt_at) - frame.receipt) <= 1
  );
}
export function filterSessions(rows, query, status, date) {
  return rows.filter(
    (r) =>
      (!status || r.status === status) &&
      (!date || new Date(r.started_at).toLocaleDateString("en-CA") === date) &&
      [r.id, ...(r.candidates || [])]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
}

/** Cap independent live observations even while the transport is silent. */
export function displayObservations(snapshot, now = Date.now()) {
  if (!snapshot) return { snapshot, next: null };
  const origin = Date.parse(snapshot.clock_at);
  const observationEnd = (stamp, limit) =>
    Number.isFinite(stamp)
      ? origin + (stamp + limit - snapshot.snapshot_monotonic) * 1000
      : 0;
  let result = snapshot;
  const deadlines = [];
  for (const [field, positive, limit] of [
    ["identity", snapshot.identity?.confirmed, 5],
    ["presentation_attack", snapshot.presentation_attack?.state === "live", 2],
  ]) {
    if (!positive) continue;
    const end = observationEnd(snapshot[field].observed_at, limit);
    if (end > now) deadlines.push(end);
    else
      result = {
        ...result,
        [field]: {
          ...snapshot[field],
          state: "stale",
          confirmed: false,
          similarity: null,
        },
      };
  }
  if (snapshot.verification?.fully_verified) {
    if (snapshot.displayDeadline > now && result === snapshot)
      deadlines.push(snapshot.displayDeadline);
    else
      result = {
        ...result,
        displayDeadline: 0,
        verification: {
          ...snapshot.verification,
          fully_verified: false,
          reason: "Fresh observations required.",
        },
      };
  }
  return {
    snapshot: result,
    next: deadlines.length ? Math.min(...deadlines) : null,
  };
}

export function drawnZone(start, end, driver) {
  const [x, y, u, v] = [...start, ...end].map((n) =>
    Math.round(1000 * Math.max(0, Math.min(1, n))),
  );
  if (Math.abs(x-u) < 10 || Math.abs(y-v) < 10) return null;
  return [Math.min(x,u), Math.min(y,v),
    driver ? Math.abs(x-u) : Math.max(x,u),
    driver ? Math.abs(y-v) : Math.max(y,v)].map(n => n / 1000);
}

export const triggerIndex = (frames) => frames.findIndex(f => f.offset_ms === 0);
