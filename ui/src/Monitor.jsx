import React, { useEffect, useState } from "react";
import {
  Fingerprint,
  ShieldCheck,
  ScanFace,
  Hand,
  Clock3,
  Activity,
  Expand,
  Radio,
} from "lucide-react";
import { Panel, Badge, Fact, Confirm, Timeline, Jump } from "./Kit.jsx";
import { Feed } from "./Feed.jsx";
import { identitySummary, selectedCandidateLabel } from "./identity.js";
import { livenessSummary } from "./liveness.js";
import { titleCase, shortId } from "./workspace.js";
import { request, elapsed } from "./api.js";
import { useResource } from "./useResource.js";

export function Monitor({ s, run, accept, busy, go, notify }) {
  const [confirm, setConfirm] = useState(false),
    [now, setNow] = useState(Date.now);
  const { value: directory, error } = useResource("/api/candidates");
  const session = s?.session,
    running = session?.status === "running",
    paused = session?.status === "paused",
    id = identitySummary(s?.identity);
  const live = livenessSummary(s?.liveness),
    pad = s?.presentation_attack,
    face = s?.driver_face,
    cabin = s?.intervention;
  const valid = s?.displayDeadline > now && s?.displayDeadline > Date.now();
  useEffect(() => {
    if (!s?.displayDeadline) return;
    const timeout = setTimeout(
      () => setNow(Date.now()),
      Math.max(0, s.displayDeadline - Date.now()) + 1,
    );
    return () => clearTimeout(timeout);
  }, [s?.displayDeadline]);
  const action = (verb) =>
    run(async () => {
      accept(await request("/api/session/" + verb, {}));
      setConfirm(false);
    });
  const currentId = s?.identity?.candidate_id || "";
  const fresh = async () => accept(await request("/api/state"));
  return (
    <div className="monitor" id="monitor">
      <div className="control-deck">
        <div className="clock">
          <Clock3 size={18} />
          <div>
            <small>Session clock</small>
            <strong>{elapsed(session?.elapsed_ms)}</strong>
          </div>
        </div>
        <Badge tone={running ? "green" : paused ? "amber" : ""}>
          {titleCase(session?.status || "idle")}
        </Badge>
        <label className="operator-select">
          Candidate
          <select
            aria-label="Selected candidate"
            value={currentId}
            disabled={!s || busy || !directory}
            onChange={(e) => {
              const candidate = e.target.value;
              run(async () => {
                await request(
                  "/api/identity/select/" + encodeURIComponent(candidate),
                  {},
                );
                await fresh();
              });
            }}
          >
            <option value="" disabled>
              Select candidate
            </option>
            {(directory?.candidates || []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.display_name}
              </option>
            ))}
          </select>
        </label>
        <div className="actions">
          <button
            className="primary"
            disabled={!s || busy || running || paused}
            onClick={() => action("start")}
          >
            Start session
          </button>
          <button
            disabled={busy || (!paused && !running)}
            onClick={() => action(paused ? "resume" : "pause")}
          >
            {paused ? "Resume" : "Pause"}
          </button>
          <button
            disabled={busy || (!paused && !running)}
            onClick={() => setConfirm(true)}
          >
            End
          </button>
          <button
            className="icon"
            aria-label="Fullscreen monitoring"
            onClick={() =>
              document
                .getElementById("monitor")
                .requestFullscreen()
                .catch(() => notify("Fullscreen unavailable", "amber"))
            }
          >
            <Expand size={15} />
          </button>
        </div>
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="signals">
        <Fact
          icon={Fingerprint}
          title="Driver identity"
          value={id.state}
          detail={
            id.confirmed +
            " · " +
            id.consecutive +
            "/" +
            (id.required || "—") +
            " · cosine " +
            id.similarity
          }
        />
        <Fact
          icon={ShieldCheck}
          title="Presentation attack"
          value={
            pad?.state === "available"
              ? "Awaiting observation"
              : titleCase(pad?.state)
          }
          detail={
            pad?.temporal_samples != null
              ? pad.temporal_samples + " temporal samples"
              : "Awaiting observation"
          }
        />
        <Fact
          icon={ScanFace}
          title="Liveness"
          value={live.state}
          detail={live.face}
        />
        <Fact
          icon={Radio}
          title="Verification lease"
          tone={valid ? "green" : "amber"}
          value={valid ? "Verified" : "Not verified"}
          detail={
            valid
              ? Math.max(
                  0,
                  Math.ceil((s.displayDeadline - Date.now()) / 1000),
                ) + " s of fresh evidence"
              : s?.verification?.fully_verified
                ? "Fresh evidence required"
                : s?.verification?.reason
          }
        />
      </div>
      <div className="feeds">
        {["driver", "cabin"].map((key) => (
          <div key={key}>
            <Feed
              id={key}
              data={s?.cameras?.[key]}
              zones={s?.monitoring_zones}
              face={face}
              hand={s?.hand_overlay}
              onSettings={() => go("Settings")}
            />
            <div className="feed-caption">
              {key === "driver" ? (
                <>
                  <ScanFace size={14} />
                  {titleCase(face?.state)} · {face?.faces ?? "—"} faces ·{" "}
                  {face?.track_id || "No track"}
                </>
              ) : (
                <>
                  <Hand size={14} />
                  {titleCase(cabin?.state)} ·{" "}
                  {cabin?.zone || "No observed zone"} ·{" "}
                  {cabin?.detected_hands ?? "—"} visible hands (max 4) ·{" "}
                  {cabin?.extra_hands ? "Extra hands; review · " : ""}
                  {cabin?.instructor_zone ? "Possible instructor-seat reach · " : ""}
                  {cabin?.seat_counts ? `Seat estimates: D ${cabin.seat_counts.driver}, I ${cabin.seat_counts.instructor}, ? ${cabin.seat_counts.uncertain} · ` : ""}
                  Pose: {titleCase(cabin?.pose_status || "not_configured")} · Ownership unconfirmed
                </>
              )}
            </div>
            <div className="feed-caption" aria-live="polite">
              <Activity size={14} />
              {s?.lighting?.[key]?.state === "no_extreme_exposure" ? (
                <>Lighting: no extreme exposure detected</>
              ) : (
                <>
                  Lighting: {titleCase(s?.lighting?.[key]?.state || "unavailable")}
                  {s?.lighting?.[key]?.scope === "face" ? " (face)" : ""}
                  {s?.lighting?.[key]?.detail ? " · " + s.lighting[key].detail : ""}
                </>
              )}
            </div>
          </div>
        ))}
      </div>
      <div className="monitor-tail">
        <Panel title="Challenge response" icon={ScanFace}>
          <div className="challenge-line">
            <strong>{live.instruction}</strong>
            <time>{live.countdown}</time>
          </div>
          <progress value={live.progress} max="100" />
          <small>
            {live.stage} · {live.progress}% · {live.fps} landmark fps
          </small>
          <button
            disabled={!running || busy}
            onClick={() =>
              run(async () => {
                await request("/api/liveness/challenge", {});
                await fresh();
              })
            }
          >
            Start new challenge
          </button>
        </Panel>
        <Panel title="Simulated inputs" icon={Activity}>
          <small>Examiner-operated pedal simulator</small>
          <div className="pedal-row">
            {["brake", "clutch"].map((key) => (
              <button
                key={key}
                disabled={!running || busy}
                aria-pressed={!!s?.pedals?.[key]}
                onClick={() =>
                  run(async () =>
                    accept(
                      await request("/api/pedal", {
                        pedal: key,
                        pressed: !s?.pedals?.[key],
                      }),
                    ),
                  )
                }
              >
                {titleCase(key)}{" "}
                <small>{s?.pedals?.[key] ? "Pressed" : "Released"}</small>
              </button>
            ))}
          </div>
        </Panel>
        <Panel
          title="Live audit"
          icon={Clock3}
          action={
            <Jump onClick={() => go("Evidence & Alerts", session?.id)}>
              Investigate
            </Jump>
          }
        >
          <Timeline
            events={(s?.events || []).slice(-12)}
            onSelect={(e) => go("Evidence & Alerts", e.session_id, e.hash)}
          />
        </Panel>
      </div>
      {confirm && (
        <Confirm
          title="End this session?"
          detail="Ending the session finalizes its audit record and report."
          action="End session"
          onClose={() => setConfirm(false)}
          onConfirm={() => action("end")}
        />
      )}
    </div>
  );
}
