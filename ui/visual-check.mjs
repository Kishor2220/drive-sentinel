import { chromium } from "@playwright/test";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import assert from "node:assert/strict";

if (process.env.DRIVE_SENTINEL_DISPOSABLE !== "1")
  throw Error("Use tests/browser_audit.py with disposable records.");
const base = process.env.DRIVE_SENTINEL_TEST_URL,
  dir = "../.test-tmp/v2-after";
const browser = await chromium.launch({
  executablePath:
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
});
const password = await readFile(
  process.env.DRIVE_SENTINEL_TEST_PASSWORD_FILE,
  "utf8",
);
const stats = [];
await mkdir(dir, { recursive: true });
try {
  for (const viewport of [
    { width: 1366, height: 768 },
    { width: 1920, height: 1080 },
    { width: 1280, height: 720 },
    { width: 390, height: 844 },
  ]) {
    const page = await browser.newPage({
      viewport,
      httpCredentials: { username: "examiner", password, origin: base },
    });
    await page.addInitScript(() => {
      window.fixtureCommits = 0;
      window.__REACT_DEVTOOLS_GLOBAL_HOOK__ = {
        supportsFiber: true,
        inject: () => 1,
        onCommitFiberRoot: () => {
          window.fixtureCommits++;
        },
        onCommitFiberUnmount: () => {},
      };
    });
    let streamSample;
    const errors = [],
      latencies = [];
    let sockets = 0,
      frames = 0,
      jpegs = 0;
    page.on("response", (r) => {
      if (r.url().endsWith("/frame") && r.status() === 200) jpegs++;
    });
    page.on("pageerror", (e) => {
      console.error(e.message);
      errors.push(e.message);
    });
    page.on("websocket", (ws) => {
      sockets++;
      ws.on("framereceived", () => frames++);
    });
    page.setDefaultTimeout(14000);
    const t = Date.now();
    await page.goto(base, { waitUntil: "domcontentloaded" });
    await page.getByText("Live", { exact: true }).first().waitFor();
    const initial = Date.now() - t,
      heap = () => page.evaluate(() => performance.memory?.usedJSHeapSize);
    const startHeap = await heap();
    const button = (name) => page.getByRole("button", { name, exact: true });
    const navigate = async (name) => {
      if (viewport.width < 800) await button("Open navigation").click();
      const t = Date.now();
      await page
        .getByRole("navigation")
        .getByRole("button", { name, exact: true })
        .click();
      await page
        .getByRole("heading", { level: 1, name, exact: true })
        .waitFor();
      latencies.push(Date.now() - t);
    };
    for (const name of [
      "Overview",
      "Live Monitoring",
      "Candidates",
      "Test Sessions",
      "Evidence & Alerts",
      "Reports",
      "System Health",
      "Settings",
    ]) {
      await navigate(name);
      if (name === "Overview") await button("View all checks").waitFor();
      if (name === "Live Monitoring") {
        const menu = page.getByLabel("Selected candidate");
        await menu.selectOption({ label: "Synthetic fixture" });
        await page
          .getByRole("img", { name: "driver live camera frame" })
          .waitFor();
        await button("Fullscreen monitoring").click();
        assert(await page.evaluate(() => !!document.fullscreenElement));
        await page.evaluate(() => document.exitFullscreen());
        await button("Start session").click();
        await page.getByRole("button", { name: /^Brake / }).click();
        streamSample = await page.evaluate(async () => {
          const started = performance.now(),
            initial = window.fixtureCommits,
            updates = { driver: 0, cabin: 0 };
          const observers = [
            ...document.querySelectorAll(".viewport image"),
          ].map((image, i) => {
            const observer = new MutationObserver((records) => {
              updates[i ? "cabin" : "driver"] += records.length;
            });
            observer.observe(image, {
              attributes: true,
              attributeFilter: ["href"],
            });
            return observer;
          });
          await new Promise((resolve) => setTimeout(resolve, 1400));
          observers.forEach((o) => o.disconnect());
          return {
            elapsed_ms: Math.round(performance.now() - started),
            react_commits: window.fixtureCommits - initial,
            displayed_jpeg_changes: updates,
          };
        });
        await button("Pause").click();
        await button("Resume").click();
      }
      if (name === "Candidates") {
        await page.getByLabel("Search candidates").fill("Synthetic");
        await page.getByText("Synthetic fixture", { exact: true }).waitFor();
        await button("Delete Synthetic fixture").click();
        await page.keyboard.press("Escape");
        await page.getByLabel("Search candidates").fill("");
        if (viewport.width === 1366) {
          await page
            .getByLabel("Candidate name", { exact: true })
            .fill("Synthetic enrollment check");
          await page.getByLabel("Enrollment source").selectOption("camera");
          assert(await button("Enroll candidate").isDisabled());
          await page.getByRole("checkbox").check();
          await button("Enroll candidate").click();
          await page.getByRole("alert").waitFor();
          await button("Dismiss notification").click();
          await page.getByRole("checkbox").uncheck();
          await page.getByLabel("Candidate name", { exact: true }).fill("");
        }
      }
      if (name === "Test Sessions") {
        await page.getByLabel("State", { exact: true }).selectOption("running");
        await button("View report").first().waitFor();
      }
      if (name === "Evidence & Alerts") {
        await page
          .getByLabel("Category", { exact: true })
          .selectOption("Simulated pedal");
        await page
          .getByRole("button", { name: /Pedal pressed/i })
          .first()
          .click();
        await page.getByText("Event #", { exact: false }).first().waitFor();
        if (viewport.width === 1366) {
          const frame = page
            .getByRole("button", { name: /Inspect (driver|cabin) evidence/ })
            .first();
          await frame.click();
          await button("Actual size").click();
          await button("Fullscreen image").click();
          await page.evaluate(() => document.exitFullscreen());
          await button("Close").click();
        }
      }
      if (name === "Reports") {
        await navigate("Live Monitoring");
        await button("End").click();
        await button("End session").click();
        await page.waitForFunction(
          () =>
            !document.querySelector(".control-deck button.primary")?.disabled,
        );
        await navigate("Reports");
        await page.locator(".report-row").first().click();
        for (const ext of ["PDF", "JSON"]) {
          const d = page.waitForEvent("download");
          await page.getByRole("link", { name: "Download " + ext }).click();
          assert.equal(await (await d).failure(), null);
        }
        await page
          .getByText("Offline export and verification commands")
          .click();
        await page.getByText(/--fingerprint YOUR_RETAINED_SHA256/).waitFor();
      }
      if (name === "System Health") {
        await page
          .getByText(/required checks passed/i)
          .first()
          .waitFor();
        await button("Check again").click();
        await page.getByText("Server connection untested").waitFor();
      }
      if (name === "Settings") {
        const left = page.getByLabel("Left", { exact: true });
        await left.fill((await left.inputValue()) === "0.12" ? "0.10" : "0.12");
        await button("Save zones").click();
        await page.getByText("Monitoring zones saved").waitFor();
        if (viewport.width === 1366) {
          await left.fill(".98");
          await button("Save zones").click();
          await page.getByRole("alert").waitFor();
          await button("Reset edits").click();
        }

        await page.getByLabel("Driver source").fill("off");
        await navigatePrompt();
        await page
          .getByRole("dialog")
          .getByRole("button", { name: "Cancel" })
          .click();
        await page.getByLabel("Driver source").fill("");
        await button("Preview driver").click();
        await page
          .getByRole("img", { name: "driver live camera frame" })
          .waitFor();
        async function navigatePrompt() {
          if (viewport.width < 800) await button("Open navigation").click();
          await page
            .getByRole("navigation")
            .getByRole("button", { name: "Overview", exact: true })
            .click();
        }
      }
      await page.locator(".work-indicator").waitFor({ state: "hidden" });
      await page.evaluate(() => window.scrollTo(0, 0));
      if (name === "Live Monitoring" && viewport.width >= 1280)
        assert(
          await button("Start new challenge").evaluate(
            (b) => b.getBoundingClientRect().bottom <= innerHeight,
          ),
          "Challenge button below viewport",
        );
      await page.screenshot({
        path:
          dir +
          "/" +
          viewport.width +
          "-" +
          name.replaceAll(" ", "-").replaceAll("&", "and") +
          ".png",
      });
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        "Overflow on " + name + " at " + viewport.width,
      );
    }
    assert.equal(sockets, 1, "Navigation opened additional WebSockets");
    assert.deepEqual(errors, []);
    stats.push({
      width: viewport.width,
      initial_ms: initial,
      navigation_ms: latencies,
      websocket_connections: sockets,
      received_snapshots: frames,
      jpeg_responses: jpegs,
      monitoring_sample: streamSample,
      start_heap_bytes: startHeap,
      end_heap_bytes: await heap(),
    });
    if (viewport.width === 1366) {
      await page.route("**/api/history", (r) =>
        r.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Fixture storage unavailable" }),
        }),
      );
      await navigate("Test Sessions");
      await page.getByText("Fixture storage unavailable").waitFor();
      await page.unroute("**/api/history");
      await button("Retry").click();
      await button("View report").first().waitFor();
      await page.route("**/api/readiness", (r) =>
        r.fulfill({ status: 401, body: "Expired" }),
      );
      await navigate("System Health");
      await button("Sign in again").waitFor();
      assert.equal(
        await page.getByRole("button", { name: "Check again" }).count(),
        0,
      );
    }
    await page.close();
  }
  // Isolated UI-only fixture. No positive biometric result is written to the application.
  const fixture = await browser.newPage({
    httpCredentials: { username: "examiner", password, origin: base },
  });
  let send;
  await fixture.routeWebSocket("**/ws", (socket) => {
    send = () =>
      socket.send(
        JSON.stringify({
          events: [],
          history: [],
          cameras: {},
          clock_at: new Date().toISOString(),
          snapshot_monotonic: 10,
          session: { status: "running", id: "ui-fixture", elapsed_ms: 0 },
          identity: { state: "matched", confirmed: true, observed_at: 10 },
          presentation_attack: { state: "live", observed_at: 10 },
          verification: { fully_verified: true, expires_in_s: 1 },
        }),
      );
    send();
  });
  await fixture.goto(base);
  await fixture
    .getByRole("navigation")
    .getByRole("button", { name: "Live Monitoring" })
    .click();
  send();
  await fixture.getByText("Verified", { exact: true }).waitFor();
  await fixture
    .getByText("Not verified", { exact: true })
    .waitFor({ timeout: 2200 });
  await fixture.close();
  await writeFile(dir + "/measurements.json", JSON.stringify(stats, null, 2));
  console.log(JSON.stringify(stats));
} finally {
  await browser.close();
}
