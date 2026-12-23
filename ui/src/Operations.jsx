import React, { useState } from "react";
import {
  Activity,
  ArrowRight,
  ClipboardCheck,
  Database,
  FileClock,
  Focus,
  ShieldCheck,
  Video,
  Users,
  Radio,
  ScanFace,
} from "lucide-react";
import {
  Panel,
  Badge,
  Fact,
  Jump,
  Timeline,
  FetchState,
  Empty,
} from "./Kit.jsx";
import { useResource } from "./useResource.js";
import { elapsed, localTime } from "./api.js";
import { selectedCandidateLabel } from "./identity.js";
import { titleCase, shortId, category } from "./workspace.js";

const groups = {
  "Camera systems": ["driver camera", "cabin camera"],
  "AI models": [
    "face_detection_yunet",
    "face_recognition_sface",
    "face_landmarker",
    "hand_landmarker",
    "PAD ensemble",
  ],
  "Candidate readiness": ["Selected candidate"],
  "Database and storage": ["SQLite", "Storage reserve"],
  "Security and signing": ["Signing key", "Examiner access"],
  "Live connection": ["WebSocket client"],
  "Monitoring zones": ["Configured zones", "Lighting", "Seat association"],
  Calibration: ["Optical calibration"],
};
const names = {
  face_detection_yunet: "Face detector",
  face_recognition_sface: "Face recognizer",
  face_landmarker: "Face landmarks",
  hand_landmarker: "Hand landmarks",
};
export function Health({ go }) {
  const [v, set] = useState(0),
    r = useResource("/api/readiness", v),
    h = useResource("/api/health", v),
    checks = r.value?.checks || [],
    req = checks.filter((c) => c.required),
    missing = req.filter((c) => !c.ok);
  return (
    <>
      <div className="section-lead">
        <div>
          <small>System health</small>
          <h2>Pre-test readiness</h2>
          <p>
            {r.at
              ? "Checked " + r.at.toLocaleTimeString()
              : "Reading local prerequisites"}
          </p>
        </div>
        <button onClick={() => set(v + 1)}>Check again</button>
      </div>
      {r.value ? (
        <>
          <div className="readiness-summary">
            <ShieldCheck size={30} />
            <div>
              <strong>
                {req.length - missing.length} of {req.length} required checks
                passed
              </strong>
              <p>
                {missing.length
                  ? "Resolve the required checks below."
                  : "Required checks passed at refresh."}
              </p>
            </div>
            <Badge tone={missing.length ? "amber" : "green"}>
              {missing.length ? missing.length + " blockers" : "Ready"}
            </Badge>
          </div>
          <div className="check-groups">
            {Object.entries(groups).map(([group, keys]) => (
              <Panel key={group} title={group}>
                {checks
                  .filter((c) => keys.includes(c.name))
                  .map((c) => (
                    <div className="check-row" key={c.name}>
                      <div>
                        <strong title={c.name}>
                          {names[c.name] || titleCase(c.name)}
                        </strong>
                        {!c.ok && <small>{c.guidance}</small>}
                      </div>
                      <Badge tone={c.ok ? "green" : c.required ? "amber" : ""}>
                        {c.ok
                          ? "Available"
                          : c.required
                            ? "Required"
                            : "Optional"}
                      </Badge>
                    </div>
                  ))}
                {[
                  "Camera systems",
                  "Monitoring zones",
                  "Calibration",
                  "Candidate readiness",
                ].includes(group) && (
                  <Jump
                    onClick={() =>
                      go(
                        group === "Candidate readiness"
                          ? "Candidates"
                          : "Settings",
                      )
                    }
                  >
                    Open{" "}
                    {group === "Candidate readiness" ? "directory" : "settings"}
                  </Jump>
                )}
              </Panel>
            ))}
          </div>
        </>
      ) : (
        <FetchState result={r} onRetry={() => set(v + 1)} />
      )}
      <Panel title="Local diagnostics" icon={Database}>
        {h.value ? (
          <div className="metrics-row">
            <Fact
              title="SQLite file"
              value={h.value.database.bytes.toLocaleString() + " B"}
            />
            <Fact
              title="Runtime files"
              value={h.value.storage.runtime_bytes.toLocaleString() + " B"}
            />
            <Fact title="WebSocket clients" value={h.value.websocket_clients} />
            <Fact
              title="PostgreSQL"
              value={
                h.value.synchronization.configured ? "Configured" : "Optional"
              }
              detail="Server connection untested"
            />
          </div>
        ) : (
          <FetchState result={h} onRetry={() => set(v + 1)} />
        )}
      </Panel>
    </>
  );
}
export function Overview({ s, go }) {
  const [v, set] = useState(0),
    ready = useResource("/api/readiness", v),
    directory = useResource("/api/candidates"),
    rows = s?.history || [],
    latest = useResource(rows[0] ? "/api/report/" + rows[0].id : null),
    events = s?.events?.length ? s.events : latest.value?.events || [];
  const pending = ready.value?.checks.filter((c) => c.required && !c.ok) || [];
  const distribution = new Map();
  for (const e of events) {
    const name = category(e.kind);
    distribution.set(name, (distribution.get(name) || 0) + 1);
  }
  const activity = new Map();
  for (const r of rows) {
    const key = new Date(r.started_at).toLocaleDateString();
    activity.set(key, (activity.get(key) || 0) + 1);
  }
  return (
    <>
      <div className="section-lead">
        <div>
          <small>Operations overview</small>
          <h2>Examination workspace</h2>
          <p>Local monitoring, examination records and pre-test checks.</p>
        </div>
        <button className="primary" onClick={() => go("Live Monitoring")}>
          Open live monitoring <ArrowRight size={15} />
        </button>
      </div>
      <div className="signals">
        <Fact
          icon={FileClock}
          title="Examination"
          value={titleCase(s?.session?.status || "Idle")}
          detail={
            s?.session ? elapsed(s.session.elapsed_ms) : "No active session"
          }
        />
        <Fact
          icon={Users}
          title="Selected candidate"
          value={
            selectedCandidateLabel(s?.identity, directory.value?.candidates) ||
            "None selected"
          }
          detail={titleCase(s?.identity?.state || "Awaiting identity")}
        />
        <Fact
          icon={Video}
          title="Fresh camera feeds"
          value={
            s
              ? Object.values(s.cameras).filter((c) => c.status === "connected")
                  .length + " / 2"
              : "Unavailable"
          }
        />
        <Fact
          icon={ShieldCheck}
          title="Latest ended audit"
          value={
            latest.value
              ? latest.value.integrity.valid
                ? "Locally valid"
                : "Check failed"
              : rows.length
                ? "Checking"
                : "No final record"
          }
          detail={rows[0] ? shortId(rows[0].id) : "Signed at session end"}
        />
      </div>
      <div className="columns">
        <Panel
          title="Readiness at last check"
          icon={ClipboardCheck}
          action={<button onClick={() => set(v + 1)}>Refresh</button>}
        >
          {ready.value ? (
            <>
              <Badge tone={pending.length ? "amber" : "green"}>
                {pending.length
                  ? pending.length + " required checks pending"
                  : "Ready for mock test"}
              </Badge>
              <ul className="checks-mini">
                {pending.slice(0, 4).map((c) => (
                  <li key={c.name}>
                    {names[c.name] || titleCase(c.name)}
                    <span>Required</span>
                  </li>
                ))}
              </ul>
              <Jump onClick={() => go("System Health")}>View all checks</Jump>
            </>
          ) : (
            <FetchState result={ready} onRetry={() => set(v + 1)} />
          )}
        </Panel>
        <Panel
          title="Examination activity"
          icon={Activity}
          action={<Jump onClick={() => go("Test Sessions")}>History</Jump>}
        >
          {rows.length ? (
            <>
              <small>
                Latest {rows.length} ended sessions · by local start date
              </small>
              <div className="bars">
                {Array.from(activity)
                  .slice(0, 6)
                  .map(([day, count]) => (
                    <div key={day}>
                      <span>{day}</span>
                      <progress
                        value={count}
                        max={Math.max(...activity.values())}
                      />
                      <b>{count}</b>
                    </div>
                  ))}
              </div>
            </>
          ) : (
            <Empty
              title="No ended examinations"
              detail="Session activity appears here after finalization."
            />
          )}
        </Panel>
      </div>
      <div className="columns">
        <Panel title="Recorded event categories" icon={Activity}>
          {events.length ? (
            <>
              <small>
                {s?.events?.length
                  ? "Latest session timeline"
                  : "Latest ended report"}{" "}
                · {events.length} events
              </small>
              <div className="bars">
                {Array.from(distribution).map(([k, n]) => (
                  <div key={k}>
                    <span>{k}</span>
                    <progress value={n} max={events.length} />
                    <b>{n}</b>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <Empty title="No event categories yet" />
          )}
        </Panel>
        <Panel
          title="Recent activity"
          icon={Radio}
          action={
            <Jump onClick={() => go("Evidence & Alerts")}>Investigate</Jump>
          }
        >
          <Timeline
            events={events.slice(-6)}
            onSelect={(e) => go("Evidence & Alerts", e.session_id, e.hash)}
          />
        </Panel>
      </div>
    </>
  );
}
