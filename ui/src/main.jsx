import React, { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Archive,
  ArrowLeftToLine,
  ArrowRightFromLine,
  Check,
  ChevronRight,
  CircleUserRound,
  FileBarChart2,
  FolderSearch,
  Gauge,
  HeartPulse,
  Menu,
  MonitorPlay,
  PanelLeftClose,
  Radio,
  Settings2,
  ShieldCheck,
  UsersRound,
  X,
} from "lucide-react";
import { useLive } from "./useLive.js";
import { consolePages, messageForError } from "./console.js";
import { Badge, Confirm } from "./Kit.jsx";
import { Overview, Health } from "./Operations.jsx";
import { Monitor } from "./Monitor.jsx";
import { Candidates } from "./Candidates.jsx";
import { Sessions, Records } from "./Records.jsx";
import { Settings } from "./Settings.jsx";
import { titleCase } from "./workspace.js";
import "./index.css";
const icons = [
  Gauge,
  MonitorPlay,
  UsersRound,
  Archive,
  FolderSearch,
  FileBarChart2,
  HeartPulse,
  Settings2,
];
function App() {
  const { state: s, connection, accept } = useLive(),
    [route, setRoute] = useState({ name: "Overview" }),
    [mobile, menu] = useState(false),
    [collapsed, collapse] = useState(false),
    [busy, setBusy] = useState(false),
    [toast, setToast] = useState(null),
    [pending, setPending] = useState(null);
  const lock = useRef(false),
    dirty = useRef(false),
    timer = useRef(),
    navRef = useRef(),
    menuRef = useRef();
  const notify = useCallback((message, tone = "teal") => {
    clearTimeout(timer.current);
    setToast({ message, tone });
    timer.current = setTimeout(() => setToast(null), 5000);
  }, []);
  useEffect(() => {
    const unload = (e) => {
      if (dirty.current) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", unload);
    return () => {
      clearTimeout(timer.current);
      window.removeEventListener("beforeunload", unload);
    };
  }, []);
  useEffect(() => {
    if (!mobile) return;
    navRef.current?.querySelector("[aria-current]")?.focus();
    const close = (e) => {
      if (e.key === "Escape") {
        menu(false);
        menuRef.current?.focus();
      }
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [mobile]);
  const navigate = (next) => {
    setRoute(next);
    menu(false);
    setPending(null);
    dirty.current = false;
  };
  const go = (name, id, event) => {
    const next = { name, id, event };
    if (dirty.current && name !== route.name) {
      setPending(next);
      menu(false);
      return;
    }
    navigate(next);
  };
  const run = async (fn) => {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      notify(messageForError(e), "red");
    } finally {
      lock.current = false;
      setBusy(false);
    }
  };
  const live = connection === "Live",
    props = { s, run, accept, busy, go, notify, dirty };
  const pages = [
      Overview,
      Monitor,
      Candidates,
      Sessions,
      Records,
      Records,
      Health,
      Settings,
    ],
    Page = pages[consolePages.indexOf(route.name)];
  return (
    <div
      className={
        "console " + (collapsed ? "slim " : "") + (mobile ? "mobile-open" : "")
      }
    >
      <a className="skip" href="#workspace">
        Skip to workspace
      </a>
      {mobile && (
        <button
          className="scrim"
          aria-label="Close navigation"
          onClick={() => menu(false)}
        />
      )}
      <aside className="rail" ref={navRef}>
        <div className="brand">
          <span className="brand-symbol">
            <ShieldCheck size={23} />
          </span>
          <div>
            <strong>Drive Sentinel</strong>
            <small>Examiner console</small>
          </div>
        </div>
        <nav aria-label="Primary navigation">
          {consolePages.map((name, i) => {
            const Icon = icons[i];
            return (
              <React.Fragment key={name}>
                {[0, 2, 6].includes(i) && (
                  <small className="nav-group">
                    {i === 0
                      ? "Workspace"
                      : i === 2
                        ? "Examination"
                        : "Administration"}
                  </small>
                )}
                <button
                  aria-current={name === route.name ? "page" : undefined}
                  title={name}
                  aria-label={name}
                  onClick={() => go(name)}
                >
                  <Icon size={18} />
                  <span>{name}</span>
                  {name === route.name && <i />}
                </button>
              </React.Fragment>
            );
          })}
        </nav>
        <div className="rail-bottom">
          <span>
            <ShieldCheck size={16} />
            Advisory operation
          </span>
          <button
            aria-label="Toggle sidebar"
            onClick={() => collapse(!collapsed)}
          >
            {collapsed ? (
              <ArrowRightFromLine size={16} />
            ) : (
              <PanelLeftClose size={16} />
            )}
            <span>Collapse sidebar</span>
          </button>
        </div>
      </aside>
      <main inert={mobile}>
        <header className="mast">
          <button
            ref={menuRef}
            className="menu icon"
            aria-expanded={mobile}
            aria-label="Open navigation"
            onClick={() => menu(!mobile)}
          >
            <Menu size={18} />
          </button>
          <div>
            <small>
              Examiner console <ChevronRight size={12} /> Workspace
            </small>
            <h1>{route.name}</h1>
          </div>
          <div className="mast-states">
            <Badge tone={live ? "green" : "amber"}>{connection}</Badge>
            <span>
              {titleCase(
                ["running", "paused"].includes(s?.session?.status)
                  ? s.session.status
                  : "No active session",
              )}
            </span>
            <span>
              <CircleUserRound size={16} /> Examiner
            </span>
          </div>
        </header>
        <div id="workspace" tabIndex="-1" className="workspace">
          {!live && (
            <div className="feedback" role="status">
              <Radio size={15} />
              {connection === "Sign in required"
                ? "Examiner access expired. Reload and sign in with the current runtime password."
                : "Connecting to the local examiner service…"}
              {connection === "Sign in required" && (
                <button onClick={() => location.reload()}>Sign in again</button>
              )}
            </div>
          )}
          {live ? (
            <Page
              {...props}
              key={route.name}
              initialId={route.id}
              initialEvent={route.event}
              reports={route.name === "Reports"}
            />
          ) : (
            connection !== "Sign in required" && (
              <div
                className="skeleton"
                aria-label="Waiting for current examiner data"
              />
            )
          )}
        </div>
      </main>
      {busy && (
        <div className="work-indicator" role="status">
          Processing request…
        </div>
      )}
      {toast && (
        <div
          className={"notice " + toast.tone}
          role={toast.tone === "red" ? "alert" : "status"}
        >
          {toast.message}
          <button
            className="icon"
            aria-label="Dismiss notification"
            onClick={() => setToast(null)}
          >
            <X size={14} />
          </button>
        </div>
      )}
      {pending && (
        <Confirm
          title="Discard unsaved settings?"
          detail="Leaving Settings discards the current edits."
          action="Discard changes"
          onClose={() => setPending(null)}
          onConfirm={() => navigate(pending)}
        />
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
