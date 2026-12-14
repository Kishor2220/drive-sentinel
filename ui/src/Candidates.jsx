import React, { useRef, useState } from "react";
import { Users, UserPlus, Trash2, Check } from "lucide-react";
import { Panel, Badge, Confirm, FetchState, Empty } from "./Kit.jsx";
import { useResource } from "./useResource.js";
import { request, localTime } from "./api.js";
import { shortId, titleCase } from "./workspace.js";

function asBase64(blob) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(r.result.split(",")[1]);
    r.onerror = () => reject(Error("Could not read the enrollment image."));
    r.readAsDataURL(blob);
  });
}
export function Candidates({ s, run, busy, notify, accept }) {
  const [v, set] = useState(0),
    r = useResource("/api/candidates", v),
    [q, search] = useState(""),
    [name, setName] = useState(""),
    [consent, setConsent] = useState(false),
    [mode, setMode] = useState("file"),
    [file, setFile] = useState(null),
    [remove, setRemove] = useState(null),
    [quality, showQuality] = useState(null),
    input = useRef();
  const rows =
    r.value?.candidates.filter((c) =>
      c.display_name.toLowerCase().includes(q.toLowerCase()),
    ) || [];
  const enroll = (e) => {
    e.preventDefault();
    run(async () => {
      if (!consent) throw Error("Consent is required.");
      let image = file;
      if (mode === "camera") {
        const res = await fetch("/api/cameras/driver/frame", {
          cache: "no-store",
        });
        if (!res.ok)
          throw Error(
            "No fresh driver frame. Check the camera in Live Monitoring.",
          );
        image = await res.blob();
      }
      if (
        !image ||
        !["image/jpeg", "image/png"].includes(image.type) ||
        image.size > 5e6
      )
        throw Error("Choose a JPEG or PNG under 5 MB.");
      const result = await request("/api/candidates", {
        display_name: name.trim(),
        consent,
        image_base64: await asBase64(image),
      });
      set(v + 1);
      showQuality(result.quality);
      setName("");
      setConsent(false);
      setFile(null);
      if (input.current) input.current.value = "";
      notify("Candidate enrolled locally", "green");
    });
  };
  return (
    <div className="columns directory">
      <Panel title="Candidate directory" icon={Users}>
        <label>
          Search candidates
          <input
            type="search"
            value={q}
            onChange={(e) => search(e.target.value)}
            placeholder="Name"
          />
        </label>
        {r.value ? (
          rows.length ? (
            rows.map((c) => (
              <div className="directory-row" key={c.id}>
                <div>
                  <strong>{c.display_name}</strong>
                  <small>
                    {c.enrollment_samples} enrollment sample(s) · consent{" "}
                    {localTime(c.consented_at)}
                  </small>
                  {s?.identity?.candidate_id === c.id && (
                    <Badge tone="teal">
                      Selected · {titleCase(s.identity.state)}
                    </Badge>
                  )}
                </div>
                <button
                  disabled={!s || busy || s.identity.candidate_id === c.id}
                  onClick={() =>
                    run(async () => {
                      await request("/api/identity/select/" + c.id, {});
                      accept(await request("/api/state"));
                      notify("Candidate selected", "green");
                    })
                  }
                >
                  Select candidate
                </button>
                <button
                  aria-label={"Delete " + c.display_name}
                  className="icon"
                  onClick={() => setRemove(c)}
                >
                  <Trash2 size={15} />
                </button>
              </div>
            ))
          ) : (
            <Empty
              title="No matching candidates"
              detail="Enroll a consenting candidate or change your search."
            />
          )
        ) : (
          <FetchState result={r} onRetry={() => set(v + 1)} />
        )}
      </Panel>
      <Panel title="Enroll a candidate" icon={UserPlus}>
        <form onSubmit={enroll}>
          <label>
            Candidate name
            <input
              required
              maxLength="120"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </label>
          <label>
            Enrollment source
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="file">Upload a local image</option>
              <option value="camera">Capture current driver frame</option>
            </select>
          </label>
          {mode === "file" ? (
            <label>
              Face image · JPEG or PNG
              <input
                ref={input}
                type="file"
                accept="image/png,image/jpeg"
                onChange={(e) => setFile(e.target.files[0])}
              />
            </label>
          ) : (
            <p>
              Seat one consenting candidate inside the driver zone. The current
              frame is captured on enrollment.
            </p>
          )}
          <label className="checkbox">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
            />
            I have explicit consent for local biometric enrollment.
          </label>
          <button
            className="primary"
            disabled={
              busy ||
              !consent ||
              !name.trim() ||
              (mode === "file"
                ? !file
                : s?.cameras?.driver?.status !== "connected")
            }
          >
            {busy ? "Processing…" : "Enroll candidate"}
          </button>
        </form>
        {quality && (
          <p role="status">
            Enrollment accepted.{" "}
            {Object.entries(quality)
              .filter(([, v]) => typeof v === "number")
              .map(([k, v]) => titleCase(k) + " " + Number(v.toFixed(2)))
              .join(" · ")}
          </p>
        )}
      </Panel>
      {remove && (
        <Confirm
          title="Delete candidate?"
          detail={
            "Permanently remove " +
            remove.display_name +
            " and the local enrollment template."
          }
          action="Delete locally"
          onClose={() => setRemove(null)}
          onConfirm={() =>
            run(async () => {
              const res = await fetch(
                "/api/candidates/" + encodeURIComponent(remove.id),
                { method: "DELETE" },
              );
              if (!res.ok)
                throw Error(
                  "Deletion failed. Check the examiner login and try again.",
                );
              setRemove(null);
              set(v + 1);
              accept(await request("/api/state"));
              notify("Candidate deleted", "amber");
            })
          }
        />
      )}
    </div>
  );
}
