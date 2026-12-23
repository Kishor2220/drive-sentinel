"""Small dependency-free PDF renderer for local examiner summaries."""
from __future__ import annotations

import re
from textwrap import wrap


def _clean(value):
    return re.sub(r"[^\x20-\x7e]", "?", str(value)).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _event_lines(event):
    payload = event.get("payload")
    p = payload if isinstance(payload, dict) else {}
    line = f"#{event.get('seq')}   {event.get('elapsed_ms', 0)} ms   {event.get('kind', 'event')}"
    fields = []
    for key in ("state", "reason", "zone", "pose_status", "pedal", "source", "automatic",
                "pedal_seq", "incident_seq", "image_unavailable"):
        if p.get(key) is not None:
            fields.append(f"{key}={p[key]}")
    for key in ("instructor_zones", "review_zones"):
        if isinstance(p.get(key), list) and p[key]:
            fields.append(key + "=" + ", ".join(map(str, p[key])))
    if event.get("replay"):
        fields.append(f"cabin samples={len(event['replay'])}")
        trigger = next((f for f in event["replay"] if f.get("offset_ms") == 0), {})
        fields.append(f"trigger receipt={trigger.get('receipt_at', 'unknown')}")
    for link in event.get("evidence", []) or []:
        if isinstance(link, dict):
            fields.append(f"{link.get('camera')}={link.get('status')}")
    return wrap(line, 94) + ["    " + part for part in wrap(" | ".join(fields), 90)]


def pdf_report(report):
    session = report["session"]
    valid = "VALID" if report["integrity"]["valid"] else "CHECK FAILED"
    pages = [[f"Started {session['started_at']}   Duration {session['elapsed_ms']} ms",
              f"Events {len(report['events'])}   Simulated pedal presses {report['simulated_pedal_presses']}",
              "Review possible reaches in the local session replay. Times are session log times.", ""]]
    for event in report["events"]:
        lines = _event_lines(event)
        if len(pages[-1]) + len(lines) > 48:
            pages.append([])
        for line in lines:
            if len(pages[-1]) == 48:
                pages.append([])
            pages[-1].append(line)
    kids = " ".join(f"{4+2*i} 0 R" for i in range(len(pages)))
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"]
    for number, lines in enumerate(pages, 1):
        content = ["BT", "/F1 14 Tf", "46 748 Td", "(Drive Sentinel  /  Examiner report) Tj",
                   "/F1 9 Tf", "0 -23 Td", f"(Session {_clean(session['id'])}   Integrity {valid}) Tj",
                   "0 -15 Td", "(ADVISORY ONLY - no automated pass or fail decision) Tj", "0 -8 Td"]
        for line in lines:
            content.extend(["0 -13 Td", f"({_clean(line)}) Tj"])
        content.extend(["1 0 0 1 46 40 Tm", f"(Page {number} / {len(pages)}) Tj", "ET"])
        stream = "\n".join(content).encode("ascii")
        objects.extend([
            ("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
             f"<< /Font << /F1 3 0 R >> >> /Contents {len(objects)+2} 0 R >>").encode(),
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"])
    out, offsets = bytearray(b"%PDF-1.4\n"), [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(out)); out.extend(f"{index} 0 obj\n".encode()); out.extend(obj); out.extend(b"\nendobj\n")
    start = len(out); out.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    out.extend(b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:]))
    out.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
    return bytes(out)
