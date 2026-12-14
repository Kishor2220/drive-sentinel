import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, ArrowUpRight, Inbox, LoaderCircle } from "lucide-react";
export function Badge({ children, tone = "" }) {
  return (
    <span className={"tag " + tone}>
      <i />
      {children}
    </span>
  );
}
export function Panel({ title, icon: Icon, action, children, className = "" }) {
  return (
    <section className={"surface " + className}>
      <header className="section-head">
        <h2>
          {Icon && <Icon size={16} />} {title}
        </h2>
        {action}
      </header>
      {children}
    </section>
  );
}
export function Empty({ title, detail }) {
  return (
    <div className="blank">
      <Inbox size={19} />
      <strong>{title}</strong>
      {detail && <small>{detail}</small>}
    </div>
  );
}
export function FetchState({ result, onRetry }) {
  return result.error ? (
    <div className="feedback" role="alert">
      <AlertTriangle size={16} />
      {result.error}
      {onRetry && <button onClick={onRetry}>Retry</button>}
    </div>
  ) : (
    <div className="fetching" role="status">
      <LoaderCircle size={16} /> Loading…
    </div>
  );
}
export function Jump({ children, onClick }) {
  return (
    <button className="link-btn" onClick={onClick}>
      {children}
      <ArrowUpRight size={14} />
    </button>
  );
}
export function Fact({ title, value, detail, icon: Icon, tone = "" }) {
  return (
    <div className="fact">
      <div className="fact-label">
        {Icon && <Icon size={15} />} {title}
      </div>
      <strong className={tone}>{value}</strong>
      {detail && <small>{detail}</small>}
    </div>
  );
}
export function Dialog({ title, onClose, children }) {
  const ref = useRef(null),
    close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const d = ref.current,
      previous = document.activeElement;
    d.showModal();
    return () => {
      d.close();
      previous?.focus();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        close.current();
      }}
    >
      <h2>{title}</h2>
      {children}
    </dialog>
  );
}
export function Confirm({ title, detail, onClose, onConfirm, action }) {
  return (
    <Dialog title={title} onClose={onClose}>
      <p>{detail}</p>
      <footer>
        <button autoFocus onClick={onClose}>
          Cancel
        </button>
        <button className="danger" onClick={onConfirm}>
          {action}
        </button>
      </footer>
    </Dialog>
  );
}
export function Timeline({ events = [], onSelect, selected }) {
  const [offset, setOffset] = useState(0);
  const pageSize = 80,
    start = Math.min(
      offset,
      Math.max(0, Math.ceil(events.length / pageSize) - 1),
    );
  const end = events.length - start * pageSize;
  return events.length ? (
    <>
      <div className="event-list">
        {events
          .slice(Math.max(0, end - pageSize), end)
          .reverse()
          .map((e) => (
            <button
              className={selected === e.hash ? "chosen" : ""}
              key={e.hash || e.seq}
              onClick={() => onSelect(e)}
            >
              <time>{new Date(e.at).toLocaleTimeString()}</time>
              <span>
                <strong>{describe(e)}</strong>
                <small>
                  {category(e.kind)} · #{e.seq}
                </small>
              </span>
            </button>
          ))}
      </div>
      {events.length > pageSize && (
        <div className="event-list-footer">
          <button disabled={start === 0} onClick={() => setOffset(start - 1)}>
            Newer events
          </button>
          <small>
            Page {start + 1} of {Math.ceil(events.length / pageSize)}
          </small>
          <button
            disabled={end <= pageSize}
            onClick={() => setOffset(start + 1)}
          >
            Older events
          </button>
        </div>
      )}
    </>
  ) : (
    <Empty
      title="No events recorded"
      detail="Events appear as this session progresses."
    />
  );
}
import { category, describe } from "./workspace.js";
