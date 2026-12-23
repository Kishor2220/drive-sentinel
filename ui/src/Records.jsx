import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Archive,
  Download,
  FileText,
  FolderSearch,
  KeyRound,
  ListFilter,
  ShieldCheck,
  ZoomIn,
} from "lucide-react";
import {
  Panel,
  Badge,
  Dialog,
  Fact,
  Jump,
  Timeline,
  Empty,
  FetchState,
} from "./Kit.jsx";
import { elapsed, localTime, mediaPath, point, request } from "./api.js";
import { useResource } from "./useResource.js";
import {
  category,
  describe,
  filterSessions,
  shortId,
  titleCase,
  triggerIndex,
} from "./workspace.js";
import { eventEvidence, basisLabel, ms } from "./camera.js";
const cats = [
  "Session",
  "Identity",
  "Liveness",
  "Anti-spoofing",
  "Cabin zone",
  "Simulated pedal",
  "Camera evidence",
];
export function Sessions({ go }) {
  const [v, set] = useState(0),
    r = useResource("/api/history", v),
    [q, search] = useState(""),
    [status, filter] = useState(""),
    [date, day] = useState(""),
    [page, paginate] = useState(0);
  const rows = filterSessions(r.value?.sessions || [], q, status, date),
    p = Math.min(page, Math.max(0, Math.ceil(rows.length / 12) - 1));
  return (
    <Panel
      title="Examination history"
      icon={Archive}
      action={<button onClick={() => set(v + 1)}>Refresh</button>}
    >
      <div className="filters">
        <label>
          Candidate or session
          <input
            type="search"
            value={q}
            onChange={(e) => {
              search(e.target.value);
              paginate(0);
            }}
          />
        </label>
        <label>
          State
          <select
            aria-label="State"
            value={status}
            onChange={(e) => {
              filter(e.target.value);
              paginate(0);
            }}
          >
            <option value="">All states</option>
            {["running", "paused", "ended"].map((x) => (
              <option key={x} value={x}>
                {titleCase(x)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Local start date
          <input
            type="date"
            value={date}
            onChange={(e) => {
              day(e.target.value);
              paginate(0);
            }}
          />
        </label>
      </div>
      {!r.value ? (
        <FetchState result={r} onRetry={() => set(v + 1)} />
      ) : rows.length ? (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {[
                    "Session",
                    "Start time",
                    "Candidate",
                    "Duration",
                    "State",
                    "Review",
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.slice(p * 12, p * 12 + 12).map((x) => (
                  <tr key={x.id}>
                    <td>{shortId(x.id)}</td>
                    <td>{localTime(x.started_at)}</td>
                    <td>{x.candidates?.join(", ") || "Unrecorded"}</td>
                    <td>{elapsed(x.elapsed_ms)}</td>
                    <td>
                      <Badge>{titleCase(x.status)}</Badge>
                    </td>
                    <td>
                      <button onClick={() => go("Evidence & Alerts", x.id)}>
                        Evidence
                      </button>{" "}
                      <button onClick={() => go("Reports", x.id)}>
                        View report
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <footer>
            <small>{rows.length} sessions · newest first</small>
            <button disabled={!p} onClick={() => paginate(p - 1)}>
              Previous
            </button>
            <button
              disabled={(p + 1) * 12 >= rows.length}
              onClick={() => paginate(p + 1)}
            >
              Next
            </button>
          </footer>
        </>
      ) : (
        <Empty
          title="No matching sessions"
          detail="Change the filters or start an examination."
        />
      )}
    </Panel>
  );
}
function imagesFor(e) {
  return eventEvidence(e);
}
function quality(e) {
  if (category(e.kind) === "Simulated pedal") return "Simulated";
  if (
    e.kind === "intervention_alert" ||
    [
      "uncertain",
      "suspected_intrusion",
      "review_required",
      "suspected_spoof",
      "mismatch",
    ].includes(e.payload?.state)
  )
    return "Review";
  return "Recorded";
}
function Replay({ frames }) {
  const trigger = triggerIndex(frames);
  const [index, seek] = useState(trigger);
  const started = useRef(false);
  const [playing, play] = useState(false);
  const [failed, fail] = useState(null);
  const current = frames[index];
  const url = mediaPath(current?.url);
  useEffect(() => {
    if (!playing) return;
    if (index >= frames.length - 1) {
      play(false);
      return;
    }
    const timer = setTimeout(() => seek(index + 1), 500);
    return () => clearTimeout(timer);
  }, [index, playing, frames.length]);
  if (!current || trigger < 0) return <p>Trigger image unavailable.</p>;
  return (
    <div>
      <h3>Cabin replay</h3>
      {url && failed !== url ?
        <img key={url} style={{width:"100%", maxHeight:360, objectFit:"contain"}}
          src={url} alt={"Cabin sample " + (index + 1)}
          onError={() => { fail(url); play(false); }} /> :
        <p role="alert">This image is missing or could not be verified.</p>}
      <p>Sample {index + 1} of {frames.length} · {index === trigger ? "Trigger" :
        (current.offset_ms > 0 ? "+" : "") + (current.offset_ms / 1000).toFixed(3) + " s"}
        {" "}· camera receipt time</p>
      {frames.length > 1 && <>
        <input type="range" min="0" max={frames.length - 1} value={index}
          aria-label="Cabin replay frame" style={{width:"100%"}}
          onChange={e => { play(false); started.current = true; seek(Number(e.target.value)); }} />
        <div className="actions">
          <button onClick={() => {
            if (!playing && (!started.current || index === frames.length - 1)) seek(0);
            started.current = true;
            play(!playing);
          }}>{playing ? "Pause" : "Play samples"}</button>
          <button onClick={() => { play(false); seek(trigger); }}>Trigger frame</button>
        </div>
        <small>Sampled images · two per second during playback. Actual gaps vary.</small>
      </>}
    </div>
  );
}

function Photo({ item, zoom }) {
  const [failed, set] = useState(false);
  return (
    <div className="evidence-photo">
      <strong>{titleCase(item.camera)} camera</strong>
      <Badge tone={item.image ? "teal" : "amber"}>
        {titleCase(item.status)}
      </Badge>
      {item.image && !failed ? (
        <button
          aria-label={"Inspect " + item.camera + " evidence"}
          onClick={() => zoom(item)}
        >
          <img
            src={item.image}
            alt={item.camera + " evidence"}
            onError={() => set(true)}
          />
          <ZoomIn size={16} />
        </button>
      ) : (
        <p>{failed ? "Stored image unavailable" : "No linked camera frame"}</p>
      )}
      <small>
        {basisLabel(item.time_basis)} · uncertainty {ms(item.uncertainty_ms)}
      </small>
      <small>
        Receipt {localTime(item.receipt_at, true)} · capture estimate{" "}
        {localTime(item.capture_at, true)}
      </small>
    </div>
  );
}
export function Records({
  s,
  initialId,
  initialEvent,
  reports,
  run,
  busy,
  notify,
}) {
  const [choice, choose] = useState(initialId || ""),
    [q, search] = useState(""),
    [type, setType] = useState(""),
    [level, setLevel] = useState(""),
    [hash, select] = useState(initialEvent || ""),
    [photo, zoom] = useState(null),
    [enlarge, setEnlarge] = useState(false),
    [v, set] = useState(0);
  const zoomRef = useRef(null),
    [fingerprint, setFingerprint] = useState(null);
  const sync = useResource(reports ? "/api/health" : null, v).value
    ?.synchronization;
  const history = useResource("/api/history", v),
    rows = history.value?.sessions || [],
    id = choice || s?.session?.id || rows[0]?.id;
  const r = useResource(id ? "/api/report/" + id : null, v),
    report = r.value;
  const active = s?.session?.id === id && s?.session?.status !== "ended";
  const events = !reports && active ? s.events : report?.events || [],
    shown = events.filter(
      (e) =>
        (!type || category(e.kind) === type) &&
        (!level || quality(e) === level),
    );
  const event = shown.find((e) => e.hash === hash) || shown.at(-1),
    links = imagesFor(event),
    allLinks = useMemo(() => events.flatMap(imagesFor), [events]);
  const row = rows.find((x) => x.id === id);
  const counts = useMemo(
    () =>
      cats.map((c) => [c, events.filter((e) => category(e.kind) === c).length]),
    [events],
  );
  const key = report?.checkpoint?.public_key;
  useEffect(() => {
    let current = true;
    if (key)
      crypto.subtle
        .digest(
          "SHA-256",
          Uint8Array.from(atob(key), (c) => c.charCodeAt(0)),
        )
        .then((hash) => {
          if (current)
            setFingerprint({
              key,
              text: Array.from(new Uint8Array(hash), (n) =>
                n.toString(16).padStart(2, "0"),
              ).join(""),
            });
        })
        .catch(() => {
          if (current) setFingerprint(null);
        });
    return () => {
      current = false;
    };
  }, [key]);
  const signature = report?.integrity.signature_valid;
  const checked =
    !!event &&
    report?.events.some((e) => e.seq === event.seq && e.hash === event.hash);
  return (
    <>
      <div className="section-lead">
        <div>
          <small>
            {reports ? "Examiner reports" : "Evidence investigation"}
          </small>
          <h2>{reports ? "Report center" : "Event inspector"}</h2>
        </div>
        <button onClick={() => set(v + 1)}>Refresh records</button>
      </div>
      <div className="records">
        <Panel title="Session index" icon={Archive}>
          <label>
            Find a session
            <input
              type="search"
              value={q}
              onChange={(e) => search(e.target.value)}
              placeholder="Candidate or session ID"
            />
          </label>
          <div className="session-index">
            {history.value ? (
              filterSessions(rows, q, "", "").map((x) => (
                <button
                  className={"report-row " + (x.id === id ? "chosen" : "")}
                  key={x.id}
                  onClick={() => {
                    choose(x.id);
                    select("");
                  }}
                >
                  <span>
                    <strong>{x.candidates?.join(", ") || shortId(x.id)}</strong>
                    <small>{localTime(x.started_at)}</small>
                  </span>
                  <Badge>{titleCase(x.status)}</Badge>
                </button>
              ))
            ) : (
              <FetchState result={history} onRetry={() => set(v + 1)} />
            )}
          </div>
          {history.value && !filterSessions(rows, q, "", "").length && (
            <Empty title="No matching sessions" />
          )}
        </Panel>
        <div className="inspect">
          {!id ? (
            <Empty
              title="No session to inspect"
              detail="Start a session to create a local audit trail."
            />
          ) : !report ? (
            <FetchState result={r} onRetry={() => set(v + 1)} />
          ) : reports ? (
            <>
              <Panel
                title="Session report"
                icon={FileText}
                action={
                  <Badge tone={report.integrity.valid ? "green" : "red"}>
                    {report.integrity.valid
                      ? "Locally valid"
                      : "Integrity failed"}
                  </Badge>
                }
              >
                <div className="metrics-row">
                  <Fact
                    title="Candidate"
                    value={row?.candidates?.join(", ") || "Unrecorded"}
                  />
                  <Fact
                    title="Duration"
                    value={elapsed(report.session.elapsed_ms)}
                  />
                  <Fact
                    title="Linked frames"
                    value={
                      allLinks.filter((i) => i.image).length +
                      " / " +
                      allLinks.length
                    }
                  />
                </div>
                <p>
                  {localTime(report.session.started_at)} · {id}
                </p>
                <div className="summary-counts">
                  {counts.map(([k, n]) => (
                    <span key={k}>
                      {k}
                      <b>
                        {k === "Anti-spoofing" && !n ? "No recorded event" : n}
                      </b>
                    </span>
                  ))}
                </div>
                <p>
                  Final signature ·{" "}
                  {signature == null
                    ? "Pending finalization"
                    : signature
                      ? "Verified locally"
                      : "Failed"}{" "}
                  · {report.integrity.events_checked} checked events
                </p>
                <div className="actions">
                  {["pdf", "json"].map((ext) => (
                    <a
                      key={ext}
                      href={"/api/report/" + id + "/download." + ext}
                    >
                      <Download size={14} />
                      Download {ext.toUpperCase()}
                    </a>
                  ))}
                  {row?.status === "ended" &&
                    sync?.configured &&
                    sync.driver_available &&
                    report.integrity.valid && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          run(async () => {
                            await request("/api/report/" + id + "/sync", {});
                            notify("Session synchronized", "green");
                          })
                        }
                      >
                        Sync to PostgreSQL
                      </button>
                    )}
                </div>
              </Panel>
              <Panel title="Independent checkpoint" icon={KeyRound}>
                <p>
                  Retain the signed manifest and its printed public-key
                  fingerprint independently. Local report integrity uses the key
                  in this installation.
                </p>
                <small>Local public-key fingerprint · SHA-256</small>
                <code className="fingerprint">
                  {fingerprint?.key === key ? fingerprint?.text : "Unavailable"}
                </code>
                <details>
                  <summary>Offline export and verification commands</summary>
                  <pre>{String.raw`.\.venv\Scripts\python.exe -m tools.checkpoints export .runtime D:\ExaminerArchive\manifest.json
.\.venv\Scripts\python.exe -m tools.checkpoints verify .runtime D:\ExaminerArchive\manifest.json --fingerprint YOUR_RETAINED_SHA256`}</pre>
                </details>
              </Panel>
            </>
          ) : (
            <>
              <Panel
                title="Audit timeline"
                icon={ListFilter}
                action={<Badge>{events.length} events</Badge>}
              >
                <div className="filters">
                  <label>
                    Category
                    <select
                      aria-label="Category"
                      value={type}
                      onChange={(e) => setType(e.target.value)}
                    >
                      <option value="">All categories</option>
                      {cats.map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Observation status
                    <select
                      aria-label="Observation status"
                      value={level}
                      onChange={(e) => setLevel(e.target.value)}
                    >
                      <option value="">All observations</option>
                      {["Recorded", "Simulated", "Review"].map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                  </label>
                </div>
                <Timeline
                  events={shown}
                  selected={event?.hash}
                  onSelect={(e) => select(e.hash)}
                />
              </Panel>
              {event && (
                <Panel
                  title={describe(event)}
                  icon={FolderSearch}
                  action={<Badge>{quality(event)}</Badge>}
                >
                  {event.payload?.state && (
                    <p>
                      {titleCase(event.payload.state)}
                      {Number.isFinite(event.payload.similarity)
                        ? " · cosine similarity " +
                          event.payload.similarity.toFixed(4)
                        : ""}
                      {event.payload.challenge
                        ? " · " + titleCase(event.payload.challenge)
                        : ""}
                      {event.payload.ownership
                        ? " · ownership " + event.payload.ownership
                        : ""}
                    </p>
                  )}
                  <p>
                    Event #{event.seq} · {localTime(event.at, true)} · elapsed{" "}
                    {point(event.elapsed_ms)}
                  </p>
                  <small>
                    {signature === true
                      ? "Final session signature verified"
                      : signature === false
                        ? "Final signature failed"
                        : "Active or unsigned session"}{" "}
                    ·{" "}
                    {!checked
                      ? "Refresh to check this event"
                      : report.integrity.valid
                        ? "Local chain checked"
                        : "Integrity check failed"}
                  </small>
                  <div className="photos">
                    {links.map((i) => (
                      <Photo
                        key={event.hash + i.camera}
                        item={i}
                        zoom={(i) => {
                          zoom(i);
                          setEnlarge(false);
                        }}
                      />
                    ))}
                  </div>
                  {!!event.replay?.length && (
                    report?.integrity.valid && checked
                      ? <Replay key={event.hash} frames={event.replay} />
                      : <p>Refresh and verify this session to review the images.</p>
                  )}
                  {!links.length && !event.replay?.length && (
                    <p>No camera evidence linked to this event.</p>
                  )}
                </Panel>
              )}
            </>
          )}
        </div>
      </div>
      {photo && (
        <Dialog
          title={titleCase(photo.camera) + " evidence"}
          onClose={() => zoom(null)}
        >
          <div ref={zoomRef} className={"zoom " + (enlarge ? "enlarged" : "")}>
            <img src={photo.image} alt="Recorded camera evidence" />
          </div>
          <footer>
            <button
              onClick={() =>
                zoomRef.current
                  .requestFullscreen()
                  .catch(() => notify("Fullscreen unavailable", "amber"))
              }
            >
              Fullscreen image
            </button>
            <button onClick={() => setEnlarge(!enlarge)}>
              {enlarge ? "Fit image" : "Actual size"}
            </button>
            <button onClick={() => zoom(null)}>Close</button>
          </footer>
        </Dialog>
      )}
    </>
  );
}
