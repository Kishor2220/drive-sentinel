import React, { useRef, useState } from "react";
import { CameraOff, Expand, ScanLine, Video } from "lucide-react";
import { Badge } from "./Kit.jsx";
import { mediaPath, localTime } from "./api.js";
import { ms, basisLabel } from "./camera.js";
import { sameFrame, titleCase } from "./workspace.js";
import { useJpeg } from "./useJpeg.js";

export function Feed({ id, data, face, hand, zones, onSettings }) {
  const host = useRef(null),
    [error, setError] = useState("");
  const frame = useJpeg(
    data?.status === "connected" ? mediaPath(data.url) : null,
  );
  const driver = id === "driver",
    current = sameFrame(driver ? face : hand, frame);
  const box = driver && current ? face.box : null,
    area = zones?.driver;
  const rect = (r, k, cls) =>
    r && (
      <rect
        key={k}
        className={cls}
        x={r[0]}
        y={r[1]}
        width={r[2]}
        height={r[3]}
        vectorEffect="non-scaling-stroke"
      />
    );
  return (
    <section className="feed surface" ref={host}>
      <header>
        <span className="channel">{driver ? "CAM 01" : "CAM 02"}</span>
        <h2>{driver ? "Driver camera" : "Cabin camera"}</h2>
        <Badge tone={frame?.image ? "green" : "amber"}>
          {frame?.image ? "Streaming" : titleCase(data?.status || "offline")}
        </Badge>
        <button
          className="icon"
          title="Fullscreen camera"
          aria-label={"Fullscreen " + id + " camera"}
          onClick={() =>
            host.current
              .requestFullscreen()
              .catch(() =>
                setError("Fullscreen is unavailable in this browser."),
              )
          }
        >
          <Expand size={15} />
        </button>
      </header>
      <div className="viewport">
        {frame?.image ? (
          <svg
            role="img"
            aria-label={id + " live camera frame"}
            viewBox={`0 0 ${frame.width} ${frame.height}`}
          >
            <image
              href={frame.image}
              width={frame.width}
              height={frame.height}
            />
            <svg
              viewBox="0 0 1 1"
              width={frame.width}
              height={frame.height}
              preserveAspectRatio="none"
            >
              {driver
                ? rect(area, "roi", "zone")
                : Object.entries(zones?.cabin || {}).map(
                    ([name, [x, y, r, b]]) =>
                      rect([x, y, r - x, b - y], name, "zone"),
                  )}
              {box && rect(box, "face", "face-box")}
              {!driver &&
                current &&
                hand.points?.map(([x, y], i) => (
                  <circle key={i} cx={x} cy={y} r=".005" fill="#5eead4" />
                ))}
              {!driver && current && hand.tracks?.map((track) => (
                <text key={track.id} x={track.wrist[0]} y={track.wrist[1]}
                  fontSize=".025" fill="#fff" stroke="#111" strokeWidth=".001">
                  H{track.id}{track.seat_association === "driver" ? " D?" :
                    track.seat_association === "instructor" ? " I?" : ""}
                </text>
              ))}
            </svg>
          </svg>
        ) : (
          <div className="no-feed">
            <CameraOff size={25} />
            <strong>
              {frame?.error ? "Waiting for a fresh JPEG" : "No live image"}
            </strong>
            {onSettings ? (
              <button onClick={onSettings}>Configure source</button>
            ) : (
              <small>Check the local camera source.</small>
            )}
          </div>
        )}
      </div>
      <details>
        <summary>
          <ScanLine size={13} /> Frame timing and calibration
        </summary>
        <p>
          {basisLabel(data?.time_basis)} · receipt{" "}
          {localTime(frame?.receipt, true)} · capture estimate{" "}
          {localTime(data?.capture_at, true)} · uncertainty{" "}
          {ms(data?.uncertainty_ms)} · receipt to decode {ms(frame?.age)}
        </p>
      </details>
      {error && <small role="alert">{error}</small>}
    </section>
  );
}
