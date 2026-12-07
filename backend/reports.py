"""Small dependency-free PDF renderer for local examiner summaries."""
from __future__ import annotations

import re


def _clean(value):
    return re.sub(r"[^\x20-\x7e]", "?", str(value)).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf_report(report):
    session = report["session"]
    lines = ["Drive Sentinel - Examiner Report", "ADVISORY ONLY - no automated pass or fail decision",
             f"Session: {session['id']}", f"Started: {session['started_at']}", f"Duration: {session['elapsed_ms']} ms",
             f"Integrity: {'VALID' if report['integrity']['valid'] else 'CHECK FAILED'}",
             f"Events: {len(report['events'])} | Simulated pedal presses: {report['simulated_pedal_presses']}"]
    for event in report["events"][:80]:
        lines.append(f"{event.get('elapsed_ms', 0)} ms | {event.get('kind', 'event')}")
    content = ["BT", "/F1 10 Tf", "50 790 Td"]
    for index, line in enumerate(lines):
        if index:
            content.append("0 -13 Td")
        content.append(f"({_clean(line)}) Tj")
    content.append("ET")
    stream = "\n".join(content).encode("ascii")
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>", b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    out, offsets = bytearray(b"%PDF-1.4\n"), [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(out)); out.extend(f"{index} 0 obj\n".encode()); out.extend(obj); out.extend(b"\nendobj\n")
    start = len(out); out.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    out.extend(b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:]))
    out.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
    return bytes(out)
