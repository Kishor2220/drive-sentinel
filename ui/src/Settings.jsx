import React, { useEffect, useState } from "react";
import { Camera, Focus, Ruler } from "lucide-react";
import { Panel, Confirm } from "./Kit.jsx";
import { Feed } from "./Feed.jsx";
import { request } from "./api.js";
import { titleCase } from "./workspace.js";
export function Settings({ s, run, busy, notify, dirty, accept }) {
  const zones = s?.monitoring_zones,
    [draft, setDraft] = useState(null),
    [key, choose] = useState("driver"),
    [name, setName] = useState(""),
    [driver, setDriver] = useState(""),
    [cabin, setCabin] = useState(""),
    [confirm, setConfirm] = useState(false),
    [preview, view] = useState(null);
  const config = draft || zones,
    locked = !s || s.session?.status === "running" || busy;
  useEffect(() => {
    dirty.current = !!(draft || driver || cabin);
    return () => {
      dirty.current = false;
    };
  }, [draft, driver, cabin, dirty]);
  const rect = key === "driver" ? config?.driver : config?.cabin?.[key],
    isDriver = key === "driver";
  const coords = rect
    ? isDriver
      ? rect
      : [rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1]]
    : null;
  const edit = (i, value) => {
    const next = rect.slice();
    next[i] = value;
    setDraft(
      isDriver
        ? { ...config, driver: next }
        : { ...config, cabin: { ...config.cabin, [key]: next } },
    );
  };
  const apply = () =>
    run(async () => {
      await request("/api/cameras/config", { driver, cabin });
      setConfirm(false);
      setDriver("");
      setCabin("");
      accept(await request("/api/state"));
      notify("Sources applied. Check live preview for fresh frames.", "teal");
    });
  return (
    <>
      <div className="columns">
        <Panel title="Camera sources" icon={Camera}>
          <p>
            Enter both sources to reconnect. Use a USB index, a private HTTP
            MJPEG address or off. Current addresses stay private.
          </p>
          <div className="filters">
            <label>
              Driver source
              <input
                value={driver}
                onChange={(e) => setDriver(e.target.value)}
                placeholder="Index, private URL or off"
                autoComplete="off"
              />
            </label>
            <label>
              Cabin source
              <input
                value={cabin}
                onChange={(e) => setCabin(e.target.value)}
                placeholder="Index, private URL or off"
                autoComplete="off"
              />
            </label>
          </div>
          <button
            disabled={locked || !driver.trim() || !cabin.trim()}
            onClick={() => setConfirm(true)}
          >
            Apply and reconnect
          </button>
          <p>
            {s?.session?.status === "running"
              ? "Pause the session to change configuration."
              : "Test a connection by checking its current frame."}
          </p>
          <div className="actions">
            {["driver", "cabin"].map((k) => (
              <button key={k} onClick={() => view(preview === k ? null : k)}>
                {preview === k ? "Close" : "Preview"} {k}
              </button>
            ))}
          </div>
          {preview && (
            <Feed id={preview} data={s?.cameras?.[preview]} zones={zones} />
          )}
        </Panel>
        <Panel title="Optical calibration" icon={Ruler}>
          <p>
            Use a visible timing cue on the stationary rig. Run the calibration
            helper from the project directory and record the signed offsets and
            uncertainty.
          </p>
          <pre>.\calibrate.ps1</pre>
          {["driver", "cabin"].map((k) => (
            <p key={k}>
              {titleCase(k)} ·{" "}
              {s?.cameras?.[k]?.delay_ms == null
                ? "No measured delay"
                : s.cameras[k].delay_ms + " ms cue-to-receipt"}
            </p>
          ))}
        </Panel>
      </div>
      <Panel title="Monitoring rectangles" icon={Focus}>
        {config && rect ? (
          <>
            <div className="zone-editor">
              <div>
                <label>
                  Monitoring zone
                  <select value={key} onChange={(e) => choose(e.target.value)}>
                    <option value="driver">Driver face region</option>
                    {Object.keys(config.cabin).map((n) => (
                      <option key={n} value={n}>
                        Cabin · {n}
                      </option>
                    ))}
                  </select>
                </label>
                <svg
                  className="geometry"
                  viewBox="0 0 320 180"
                  aria-label="Normalized rectangle preview"
                >
                  <rect x="0" y="0" width="320" height="180" fill="#081220" />
                  <path
                    d="M80 0v180m80-180v180m80-180v180M0 45h320M0 90h320M0 135h320"
                    stroke="#26374b"
                  />
                  <rect
                    x={coords[0] * 320}
                    y={coords[1] * 180}
                    width={Math.max(0, coords[2]) * 320}
                    height={Math.max(0, coords[3]) * 180}
                    fill="#17b8ab33"
                    stroke="#49d5ca"
                  />
                </svg>
              </div>
              <div>
                <small>Normalized image coordinates · top-left origin</small>
                <div className="coord-inputs">
                  {(isDriver
                    ? ["Left", "Top", "Width", "Height"]
                    : ["Left", "Top", "Right", "Bottom"]
                  ).map((n, i) => (
                    <label key={n}>
                      {n}
                      <input
                        type="number"
                        min="0"
                        max="1"
                        step=".01"
                        value={rect[i]}
                        onChange={(e) =>
                          edit(
                            i,
                            e.target.value === "" ? "" : Number(e.target.value),
                          )
                        }
                      />
                    </label>
                  ))}
                </div>
                <label>
                  New cabin zone name
                  <input
                    value={name}
                    maxLength="40"
                    onChange={(e) => setName(e.target.value)}
                  />
                </label>
                <div className="actions">
                  <button
                    disabled={
                      !name.trim() ||
                      name.trim() === "driver" ||
                      Object.hasOwn(config.cabin, name.trim()) ||
                      Object.keys(config.cabin).length >= 12
                    }
                    onClick={() => {
                      const n = name.trim();
                      setDraft({
                        ...config,
                        cabin: {
                          ...config.cabin,
                          [n]: [0.25, 0.25, 0.75, 0.75],
                        },
                      });
                      choose(n);
                      setName("");
                    }}
                  >
                    Add zone
                  </button>
                  <button
                    disabled={isDriver || Object.keys(config.cabin).length < 2}
                    onClick={() => {
                      const next = { ...config.cabin };
                      delete next[key];
                      setDraft({ ...config, cabin: next });
                      choose("driver");
                    }}
                  >
                    Remove zone
                  </button>
                </div>
              </div>
            </div>
            <footer>
              <small>
                {draft ? "Unsaved zone changes" : "Saved configuration"}
              </small>
              <button
                disabled={!draft}
                onClick={() => {
                  setDraft(null);
                  choose("driver");
                }}
              >
                Reset edits
              </button>
              <button
                className="primary"
                disabled={locked || !draft}
                onClick={() =>
                  run(async () => {
                    if (
                      [draft.driver, ...Object.values(draft.cabin)].some((r) =>
                        r.some((n) => !Number.isFinite(n)),
                      )
                    )
                      throw Error("Enter every coordinate.");
                    await request("/api/cameras/zones", draft);
                    accept(await request("/api/state"));
                    setDraft(null);
                    notify("Monitoring zones saved", "green");
                  })
                }
              >
                Save zones
              </button>
            </footer>
          </>
        ) : (
          <p>Waiting for the live configuration.</p>
        )}
      </Panel>
      {confirm && (
        <Confirm
          title="Reconnect both cameras?"
          detail="Both acquisition workers will restart. Stored evidence stays available."
          action="Reconnect"
          onConfirm={apply}
          onClose={() => setConfirm(false)}
        />
      )}
    </>
  );
}
