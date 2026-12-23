import test from "node:test";
import assert from "node:assert/strict";
import {
  category,
  describe,
  filterSessions,
  sameFrame,
  verificationDeadline,
} from "./workspace.js";
test("a positive lease is capped by server age, PAD freshness and the lease deadline", () => {
  const snap = {
    clock_at: new Date(10000).toISOString(),
    snapshot_monotonic: 20,
    session: { status: "running" },
    presentation_attack: { observed_at: 19 },
    identity: { observed_at: 19 },
    verification: { fully_verified: true, expires_in_s: 25 },
  };
  assert.equal(verificationDeadline(snap, 12000), 11000);
  snap.verification.expires_in_s = 0;
  assert.equal(verificationDeadline(snap, 12000), 10000);
  snap.session.status = "paused";
  assert.equal(verificationDeadline(snap), 0);
});
test("only the exact image and sequence can carry a moving overlay", () => {
  const o = { frame_seq: 4, receipt_at: new Date(1000).toISOString() };
  assert.ok(sameFrame(o, { seq: "4", receipt: 1000 }));
  assert.equal(sameFrame(o, { seq: "3", receipt: 1000 }), false);
  assert.equal(sameFrame(o, { seq: "4", receipt: 4000 }), false);
  assert.equal(sameFrame(null, {}), false);
});
test("candidate and state filters intersect and event descriptions preserve observations", () => {
  const rows = [
    { id: "1", status: "paused", candidates: ["Rin"] },
    { id: "2", status: "ended", candidates: ["Rin"] },
  ];
  assert.deepEqual(filterSessions(rows, "rin", "paused", ""), rows.slice(0, 1));
  assert.equal(category("cabin_zone_state_changed"), "Cabin zone");
  assert.equal(category("pedal_pressed"), "Simulated pedal");
  assert.equal(
    describe({
      kind: "identity_state_changed",
      payload: { state: "uncertain" },
    }),
    "Uncertain",
  );
});

test("independent identity and PAD indicators expire during transport silence", async () => {
  const { displayObservations } = await import("./workspace.js");
  const snapshot = {
    clock_at: new Date(5000).toISOString(),
    snapshot_monotonic: 5,
    identity: { confirmed: true, state: "matched", observed_at: 1 },
    presentation_attack: { state: "live", observed_at: 5 },
    verification: { fully_verified: true },
    displayDeadline: 6000,
  };
  assert.equal(displayObservations(snapshot, 5500).next, 6000);
  const first = displayObservations(snapshot, 6001);
  assert.equal(first.snapshot.identity.confirmed, false);
  assert.equal(first.snapshot.verification.fully_verified, false);
  assert.equal(first.snapshot.presentation_attack.state, "live");
  assert.equal(first.next, 7000);
  assert.equal(
    displayObservations(snapshot, 7000).snapshot.presentation_attack.state,
    "stale",
  );
});

test("four hands alone do not imply an intervention in live or saved captions", async () => {
  const { cabinSummary } = await import("./workspace.js");
  const p = { state: "clear", reason: "driver_zone_only", zone: "wheel",
    detected_hands: 4, extra_hands: true };
  assert.equal(cabinSummary(p), "Driver seat estimate · wheel");
  assert.equal(describe({ kind: "cabin_zone_state_changed", payload: p }), cabinSummary(p));
  assert.equal(cabinSummary({ state: "uncertain", reason: "no_visible_hands" }),
    "No hands visible · Uncertain");
});

test("review zones remain distinct from suspected reaches and legacy events still render", () => {
  const caption = (payload) => describe({ kind: "cabin_zone_state_changed", payload });
  assert.equal(caption({state:"review_required",review_zones:["wheel"]}),
    "Seat unknown, review · wheel");
  assert.equal(caption({ state:"suspected_intrusion", instructor_zones:["gear","wheel"],
    review_zones:["brake"] }), "Possible instructor reach · gear, wheel / Seat unknown, review · brake");
  assert.equal(caption({ state:"suspected_intrusion",zone:"wheel" }), "Suspected intrusion · wheel");
});

import { drawnZone, triggerIndex } from "./workspace.js";
test("reverse drags, clamping and different driver/cabin coordinate conventions", () => {
  assert.deepEqual(drawnZone([.7, .9], [.2, .3], true), [.2, .3, .5, .6]);
  assert.deepEqual(drawnZone([.7, .9], [.2, .3], false), [.2, .3, .7, .9]);
  assert.deepEqual(drawnZone([-1, .2], [.75, 1.2], false), [0, .2, .75, 1]);
  assert.equal(drawnZone([.3, .3], [.3, .3], true), null);
});
test("replay selects the trigger and brief reaches retain the review label", () => {
  assert.equal(triggerIndex([{offset_ms:-25}, {offset_ms:0}, {offset_ms:22}]), 1);
  assert.equal(triggerIndex([{offset_ms:-1}]), -1);
  assert.equal(category("cabin_replay_saved"), "Camera evidence");
  assert.equal(describe({kind:"cabin_zone_state_changed",payload:{state:"review_required",
    reason:"brief_reach",review_zones:["gear"]}}), "Brief reach · review · gear");
});
