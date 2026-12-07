import React, {useState} from 'react';
import {Expand, X} from 'lucide-react';
import {localTime, mediaPath} from './api.js';
import {basisLabel, CAMERAS, ms} from './camera.js';
import {useJpeg} from './useJpeg.js';

const label = (value) => String(value || '').replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());

export function Camera({title, subtitle, data, live}) {
  const [fullscreen, setFullscreen] = useState(false);
  const url = live && data?.status === 'connected' ? mediaPath(data.url) : null;
  const frame = useJpeg(url);
  const state = !live ? 'Status unavailable' : frame?.image ? 'Connected' :
    frame?.error ? 'Frame unavailable; retrying' :
    data?.status === 'connected' ? 'Waiting for live JPEG' : label(data?.status || 'Disconnected');
  const available = Boolean(frame?.image);
  return <section className="panel min-w-0" aria-label={title}>
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
      <div><h2 className="font-semibold">{title}</h2><p className="text-sm text-slate-400">{subtitle}</p></div>
      <div className="flex items-center gap-2"><span role="status" className={'pill '+(available ? 'border-emerald-800 bg-emerald-950/50 text-emerald-200' : 'text-slate-300')}>{state}</span><button className="icon-btn" aria-label={'Fullscreen '+title} disabled={!available} onClick={() => setFullscreen(true)}><Expand size={15}/></button></div>
    </div>
    <div className="feed-grid aspect-video overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
      {available ? <img src={frame.image} alt={title + ' live feed'} className="h-full w-full object-contain"/> :
        <div className="grid h-full place-content-center px-4 text-center text-sm text-slate-400">{data?.status === 'disabled' ? 'Camera is disabled. Configure a local source in Settings.' : 'No live image available'}</div>}
    </div>
    <details className="mt-3 text-xs text-slate-400"><summary className="cursor-pointer text-slate-300">Technical timestamps and calibration</summary><dl className="mt-3 grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-x-3 gap-y-2">
      <dt>Timestamp basis</dt><dd className="text-slate-200">{available ? basisLabel(data?.time_basis) : 'Not measured'}</dd>
      <dt>Displayed JPEG receipt</dt><dd className="text-slate-200">{available && frame.receipt != null ? localTime(frame.receipt, true) : 'Not measured'}</dd>
      <dt>Latest status capture estimate</dt><dd className="text-slate-200">{available && data?.capture_at ? localTime(data.capture_at, true) : 'Not measured'}</dd>
      <dt>Latest status capture uncertainty</dt><dd className="text-slate-200">{available ? ms(data?.uncertainty_ms) : 'Not measured'}</dd>
      <dt>Calibrated cue-to-receipt delay</dt><dd className="text-slate-200">{available ? ms(data?.delay_ms) : 'Not measured'}</dd>
      <dt title="Clock on the same laptop, from backend receipt to browser decode; not camera or network acquisition latency">Receipt to browser decode</dt><dd className="text-slate-200">{available ? ms(frame.age) : 'Not measured'}</dd>
    </dl><p className="mt-3">Capture estimates come from the latest status snapshot. Receipt-to-decode is measured on the dashboard laptop and is not camera capture latency.</p></details>
    {fullscreen && <div className="modal-backdrop"><div className="camera-fullscreen fixed inset-4 z-50 grid place-items-center rounded-xl border border-slate-700 bg-slate-950 p-4 shadow-2xl"><button className="icon-btn absolute right-5 top-5" aria-label="Close fullscreen" onClick={() => setFullscreen(false)}><X size={18}/></button><img className="max-h-full max-w-full object-contain" src={frame.image} alt={title+' fullscreen live feed'}/></div></div>}
  </section>;
}

function EvidencePhoto({item}) {
  const [failedImage, setFailedImage] = useState(null);
  const title = CAMERAS[item.camera];
  return <figure className="min-w-0 rounded-lg border border-slate-800 bg-slate-950 p-3">
    <figcaption className="flex flex-wrap items-center justify-between gap-2">
      <strong>{title}</strong><span className={'pill '+(item.status === 'matched' ? 'text-emerald-200' : 'text-amber-200')}>{label(item.status || 'Unavailable')}</span>
    </figcaption>
    {item.image && item.image !== failedImage
      ? <img className="mt-2 max-h-56 w-full rounded-lg object-contain" src={item.image} alt={title + ' evidence'} onError={() => setFailedImage(item.image)}/>
      : <p className="mt-2 text-xs text-slate-400">{item.image ? 'Evidence image unavailable.' : 'No linked image for this camera.'}</p>}
    <dl className="mt-3 grid grid-cols-2 gap-1.5 text-xs text-slate-400">
      <dt>Timestamp basis</dt><dd>{basisLabel(item.time_basis)}</dd>
      <dt>Laptop receipt</dt><dd>{localTime(item.receipt_at, true)}</dd>
      <dt>Estimated capture</dt><dd>{localTime(item.capture_at, true)}</dd>
      <dt>Offset from event</dt><dd>{ms(item.offset_ms)}</dd>
      <dt>Capture uncertainty</dt><dd>{ms(item.uncertainty_ms)}</dd>
      <dt>Frame sequence</dt><dd>{Number.isInteger(item.frame_seq) ? item.frame_seq : 'Not available'}</dd>
    </dl>
    {item.time_basis === 'receipt_only' && <p className="mt-2 text-xs text-slate-400">Offset is relative to laptop receipt, not confirmed capture time.</p>}
  </figure>;
}

export function EvidenceFrames({items, seq}) {
  return <div className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
    {items.map(item => <EvidencePhoto key={`${seq}:${item.camera}:${item.frame_seq}`} item={item}/>)}
  </div>;
}
