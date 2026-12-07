import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {elapsed, localTime, mediaPath, point, request} from './api.js';
import {useLive} from './useLive.js';
import {Camera, EvidenceFrames} from './Camera.jsx';
import {eventEvidence} from './camera.js';
import {identitySummary, selectedCandidateLabel} from './identity.js';
import {livenessSummary} from './liveness.js';
import './index.css';

const label = (s = '') => String(s).replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());
const idText = (id = '') => String(id).slice(0, 12);
const color = (tone) => ({
  good: 'border-emerald-800 bg-emerald-950/50 text-emerald-200',
  warn: 'border-amber-800 bg-amber-950/50 text-amber-200',
  bad: 'border-red-800 bg-red-950/50 text-red-200',
  neutral: 'border-slate-700 bg-slate-900 text-slate-300'
})[tone || 'neutral'];
function Badge({tone, children}) { return <span className={'pill '+color(tone)}>{children}</span>; }
function Integrity({value}) {
  if (!value) return null;
  return <div className="mt-3 flex flex-wrap items-center gap-2">
    <Badge tone={value.valid ? 'good' : 'bad'}>{value.valid ? 'Integrity valid' : 'Integrity check failed'}</Badge>
    <span className="text-xs text-slate-400">{value.events_checked ?? 0} events checked · Signature {value.signature_valid === true ? 'verified' : value.signature_valid === false ? 'not verified' : 'not available'}</span>
  </div>;
}
function Timeline({events = [], clockAt}) {
  const [selected, setSelected] = useState(null);
  const active = selected === null ? null : events[selected];
  const evidence = eventEvidence(active);
  const previousEvidence = mediaPath(active?.payload?.evidence_url) || mediaPath(active?.evidence_url);
  return <section className="panel min-w-0">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="font-semibold">Event timeline</h2>
      <span className="text-xs text-slate-400">{events.length} event{events.length === 1 ? '' : 's'}</span>
    </div>
    {clockAt && <p className="mt-1 text-xs text-slate-400">Master clock: {localTime(clockAt)}</p>}
    {events.length ? <ol className="mt-3 max-h-72 divide-y divide-slate-800 overflow-auto">
      {[...events].reverse().map((e, reverseIndex) => {
        const index = events.length - 1 - reverseIndex;
        const sim = e.payload?.simulated === true || /pedal|simulat/i.test(e.kind);
        const attention = /intrusion|mismatch|warning/i.test(e.kind);
        return <li key={(e.hash || index) + ":" + index}><button type="button" aria-pressed={selected === index} onClick={() => setSelected(index)} className="flex w-full flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded px-2 py-3 text-left hover:bg-slate-800">
          <span className="text-sm">{label(e.kind)}{typeof e.payload?.pedal === 'string' ? ` · ${label(e.payload.pedal)}` : ''}{typeof e.payload?.pressed === 'boolean' ? ` · ${e.payload.pressed ? 'pressed' : 'released'}` : ''}</span>
          <span className="flex items-center gap-2"><span className="font-mono text-xs text-cyan-200">{point(e.elapsed_ms)}</span>{sim && <Badge tone="warn">Simulated</Badge>}{attention && <Badge tone="warn">Review</Badge>}</span>
        </button></li>;
      })}
    </ol> : <p className="mt-4 text-sm text-slate-400">Start a session to record events.</p>}
    <div className="mt-4 rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-sm" aria-label="Evidence viewer">
      <h3 className="font-semibold">Evidence viewer</h3>
      {!active ? <p className="mt-1 text-slate-400">Select a timeline event to inspect its record.</p> : <>
        <p className="mt-1 text-slate-300">Event #{Number.isInteger(active.seq) ? active.seq : "?"} · {localTime(active.at)}</p>
        {active.hash && <p className="mt-1 break-all font-mono text-xs text-slate-400">SHA-256: {active.hash}</p>}
        {evidence.length ? <EvidenceFrames items={evidence} seq={active.seq}/> : previousEvidence ? <img className="mt-3 max-h-56 rounded-lg" src={previousEvidence} alt={'Evidence for event '+active.seq}/> : <p className="mt-2 text-slate-400">No camera evidence linked to this event.</p>}
      </>}
    </div>
  </section>;
}
async function imageBase64(file) {
  if (!file || !/^image\/(jpeg|png)$/i.test(file.type) || file.size > 5_000_000) throw Error('Choose a JPEG or PNG under 5 MB. The image is processed locally and is not retained.');
  const data = await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = reject; reader.readAsDataURL(file); });
  return String(data).split(',', 2)[1];
}
function Candidates({run, disabled, identity, onIdentity}) {
  const [items, setItems] = useState([]), [name, setName] = useState(''), [consent, setConsent] = useState(false), [file, setFile] = useState(null), [selected, setSelected] = useState(null), [result, setResult] = useState(null);
  const load = async () => setItems((await request('/api/candidates')).candidates);
  useEffect(() => { load().catch(() => {}); }, []);
  async function enroll() { await run(async () => { const image_base64 = await imageBase64(file); await request('/api/candidates', {display_name:name, consent, image_base64}); setName(''); setConsent(false); setFile(null); await load(); }); }
  async function authenticate() { await run(async () => { const image_base64 = await imageBase64(file); setResult(await request('/api/candidates/'+encodeURIComponent(selected)+'/authenticate', {image_base64})); }); }
  async function monitor() { await run(async () => { const next = await request('/api/identity/select/'+encodeURIComponent(selected), {}); setResult(next); onIdentity(next); }); }
  async function remove(id) { await run(async () => { const response = await fetch('/api/candidates/'+encodeURIComponent(id), {method:'DELETE'}); if (!response.ok) throw Error('Could not delete candidate.'); if (selected === id) setSelected(null); await load(); }); }
  return <section className="panel" aria-label="Candidate identity management"><h2 className="font-semibold">Candidate identity</h2><p className="mt-1 text-sm text-slate-400">Face images are processed locally for enrollment or authentication and are not stored. Automated results are advisory only.</p>
    <div className="mt-3 grid gap-2 sm:grid-cols-2"><input className="btn text-left" value={name} maxLength="120" placeholder="Candidate name" onChange={e => setName(e.target.value)}/><input className="btn" type="file" accept="image/jpeg,image/png" onChange={e => setFile(e.target.files?.[0] || null)}/></div>
    <label className="mt-3 flex gap-2 text-sm text-slate-300"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)}/> I have explicit consent for local biometric processing.</label>
    <div className="mt-3 flex flex-wrap gap-2"><button className="btn primary" disabled={disabled || !name || !file || !consent} onClick={enroll}>Enroll candidate</button>{selected && <><button className="btn" disabled={disabled || !file} onClick={authenticate}>Authenticate selected</button><button className="btn" disabled={disabled} onClick={monitor}>Select for driver monitoring</button></>}</div>
    <div className="mt-3 flex flex-wrap gap-2">{items.length ? items.map(item => <div key={item.id} className={'rounded border p-2 text-sm '+(selected === item.id ? 'border-cyan-500' : 'border-slate-700')}><button type="button" onClick={() => setSelected(item.id)}>{item.display_name} · {item.enrollment_samples} sample{item.enrollment_samples === 1 ? '' : 's'}</button><button className="ml-2 text-rose-300" disabled={disabled} onClick={() => remove(item.id)}>Delete</button></div>) : <span className="text-sm text-slate-400">No locally enrolled candidates.</span>}</div>
    {identity?.candidate_id && <p className="mt-3 rounded-lg border border-cyan-800 bg-cyan-950/30 p-2 text-sm text-cyan-100">Selected for driver monitoring: <strong>{selectedCandidateLabel(identity, items)}</strong> · {identitySummary(identity).state}</p>}
    {result && <p className="mt-3 text-sm text-slate-300">{result.candidate ? <>{result.candidate.display_name}: <strong>{label(result.result)}</strong> · similarity {result.similarity} · {result.advisory}</> : <>Driver monitoring: {identitySummary(result).state} · advisory only.</>}</p>}
  </section>;
}
function CameraSetup({run, disabled}) {
  const [driver, setDriver] = useState('0'), [cabin, setCabin] = useState('off'), [message, setMessage] = useState('');
  const apply = () => run(async () => { const result = await request('/api/cameras/config', {driver, cabin}); setMessage(result.configured ? 'Sources accepted. Connecting locally…' : 'Configuration was not applied.'); });
  return <section className="panel"><h2 className="font-semibold">Camera configuration</h2><p className="mt-1 text-sm text-slate-400">Use a webcam index, Off, or a private-LAN HTTP MJPEG URL without credentials. Sources are validated locally.</p><div className="mt-3 grid gap-2 sm:grid-cols-2"><input className="btn text-left" value={driver} aria-label="Driver camera source" onChange={e => setDriver(e.target.value)}/><input className="btn text-left" value={cabin} aria-label="Cabin camera source" onChange={e => setCabin(e.target.value)}/></div><button className="btn mt-3" disabled={disabled} onClick={apply}>Apply and reconnect cameras</button>{message && <p className="mt-2 text-sm text-cyan-200">{message}</p>}</section>;
}
function Health({run, disabled}) {
  const [value, setValue] = useState(null);
  return <section className="panel"><div className="flex flex-wrap items-center justify-between gap-2"><div><h2 className="font-semibold">System health</h2><p className="mt-1 text-sm text-slate-400">Local diagnostics only; credentials are never displayed.</p></div><button className="btn" disabled={disabled} onClick={() => run(async () => setValue(await request('/api/health')))}>Refresh health</button></div>{value && <div className="mt-3 grid gap-2 text-sm sm:grid-cols-2"><p>Database: <strong>{value.database.available ? 'available' : 'unavailable'}</strong></p><p>Models: <strong>{value.models.face && value.models.hand ? 'available' : 'missing'}</strong></p><p>WebSocket clients: {value.websocket_clients}</p><p>PostgreSQL: {value.synchronization.configured ? 'configured locally' : 'not configured'}</p></div>}</section>;
}
function App() {
  const {state, connection, accept} = useLive();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [report, setReport] = useState(null);
  const [integrity, setIntegrity] = useState(null);
  const [historyItems, setHistoryItems] = useState(null), [historyQuery, setHistoryQuery] = useState(''), [historyStatus, setHistoryStatus] = useState('');
  const session = state?.session;
  const running = session?.status === 'running';
  const paused = session?.status === 'paused';
  const live = connection === 'Live';
  const controlsOff = !live || busy;
  const readOnly = !live || busy;
  async function run(fn) {
    setError(''); setBusy(true);
    try { await fn(); } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  const action = verb => run(async () => {
    accept(await request('/api/session/' + verb, {}));
    setIntegrity(null);
    if (verb === 'start') setReport(null);
  });
  const pedal = key => run(async () => {
    accept(await request('/api/pedal', {pedal:key, pressed: !state?.pedals?.[key]}));
    setIntegrity(null);
  });
  const liveness = () => run(async () => accept({...state, liveness: await request('/api/liveness/challenge', {})}));
  const history = id => run(async () => {
    setReport(await request('/api/report/' + encodeURIComponent(id)));
  });
  const searchHistory = () => run(async () => setHistoryItems((await request('/api/history?query='+encodeURIComponent(historyQuery)+'&status='+encodeURIComponent(historyStatus))).sessions));
  const verify = id => run(async () => {
    const value = await request('/api/integrity/' + encodeURIComponent(id));
    setIntegrity({id, value, lastSeq: state?.events?.at(-1)?.seq});
  });
  const shownIntegrity = integrity?.id === session?.id && integrity?.lastSeq === state?.events?.at(-1)?.seq ? integrity?.value : null;
  const livenessStatus = livenessSummary(state?.liveness);
  return <>
    <header className="border-b border-slate-800 bg-slate-950">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-5 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-xl border border-cyan-700 bg-cyan-950 text-sm font-black tracking-tight text-cyan-200" aria-hidden="true">DS</div>
          <div><h1 className="text-xl font-semibold tracking-tight">Drive Sentinel</h1><p className="text-xs text-slate-400">Examiner console · Stationary prototype</p></div>
        </div>
        <Badge tone={live ? 'good' : 'warn'}><span className={'h-2 w-2 rounded-full '+(live ? 'bg-emerald-400' : 'bg-amber-400')} aria-hidden="true"/>{connection}</Badge>
      </div>
    </header>
    <main className="mx-auto max-w-7xl space-y-4 px-4 py-5 sm:px-6">
      {!live && <p role="status" className="rounded-lg border border-amber-800 bg-amber-950/50 p-3 text-sm text-amber-200">Waiting for live updates from the local backend. Any displayed session information may be out of date.</p>}
      {error && <p role="alert" className="rounded-lg border border-red-800 bg-red-950/50 p-3 text-sm text-red-200">{error}</p>}
      <section className="panel grid gap-4 lg:grid-cols-[1fr_auto] lg:items-center" aria-label="Session controls">
        <div><div className="flex flex-wrap items-center gap-2"><p className="eyebrow">Common session clock</p><Badge tone={running ? 'good' : paused ? 'warn' : undefined}>{label(session?.status || 'Ready')}</Badge></div>
          <p className="mt-1 font-mono text-4xl font-semibold tabular-nums tracking-tight text-cyan-100">{elapsed(session?.elapsed_ms)}</p>
          <p className="mt-1 text-xs text-slate-400">{session ? 'Session ' + idText(session.id) : 'No session started'}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button className="btn primary" disabled={controlsOff || running || paused} onClick={() => action('start')}>Start session</button>
          <button className="btn" disabled={controlsOff || (!running && !paused)} onClick={() => action(paused ? 'resume' : 'pause')}>{paused ? 'Resume' : 'Pause'}</button>
          <button className="btn text-rose-200" disabled={controlsOff || (!running && !paused)} onClick={() => action('end')}>End session</button>
        </div>
      </section>
      <section className="grid gap-4 lg:grid-cols-2" aria-label="Camera monitoring">
        <Camera title="Driver camera" subtitle="Laptop webcam · Identity verification" data={state?.cameras?.driver} live={live}/>
        <Camera title="Cabin camera" subtitle="Android camera · Instructor hand monitoring" data={state?.cameras?.cabin} live={live}/>
      </section>
      <CameraSetup run={run} disabled={readOnly}/>
      <Candidates run={run} disabled={readOnly} identity={state?.identity} onIdentity={identity => accept({...state, identity})}/>
      <div className="grid items-start gap-4 lg:grid-cols-[1fr_2fr]">
        <div className="space-y-4">
          <section className="panel">
            <h2 className="font-semibold">Session signals</h2>
            <dl className="mt-3 space-y-3 text-sm">
              <div><dt>Candidate identity</dt><dd className="mt-1 space-y-1"><Badge tone={state?.identity?.confirmed ? 'good' : state?.identity?.state === 'mismatch' ? 'bad' : 'warn'}>{identitySummary(state?.identity).state}</Badge><p className="text-xs text-slate-400">{identitySummary(state?.identity).confirmed} · similarity {identitySummary(state?.identity).similarity} · observations {identitySummary(state?.identity).consecutive}/{identitySummary(state?.identity).required || '—'}</p></dd></div>
              <div><dt>Liveness</dt><dd className="mt-1"><Badge tone={state?.liveness?.state === 'completed' ? 'good' : state?.liveness?.state === 'timed_out' || state?.liveness?.state === 'unavailable' ? 'bad' : 'warn'}>{livenessStatus.state}</Badge></dd></div>
              <div className="flex flex-wrap justify-between gap-2"><dt>Instructor hand alerts</dt><dd><Badge>{state?.cameras?.cabin?.intervention_status ? label(state.cameras.cabin.intervention_status) : 'Not enabled'}</Badge></dd></div>
            </dl>
            <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950/60 p-3" aria-label="Liveness challenge">
              <div className="flex flex-wrap items-center justify-between gap-2"><p className="font-semibold text-cyan-100">{livenessStatus.instruction}</p><span className="font-mono text-lg text-cyan-200">{livenessStatus.countdown}</span></div>
              <p className="mt-1 text-xs text-slate-400">State: {livenessStatus.state} · Progress: {livenessStatus.progress}% · Stage: {livenessStatus.stage}</p>
              <p className="mt-1 text-xs text-slate-400">{livenessStatus.face} · {livenessStatus.camera} · Landmark processing: {livenessStatus.fps} fps</p>
              {state?.liveness?.detail && <p className="mt-1 text-xs text-amber-200">{state.liveness.detail}</p>}
              <button className="btn mt-3" disabled={controlsOff} onClick={liveness}>Start new liveness challenge</button>
            </div>
            <div className="mt-4 border-t border-slate-800 pt-4">
              <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-semibold">Instructor pedals</h3><Badge tone="warn">Simulated input</Badge></div>
              <div className="mt-3 flex flex-wrap gap-2">
                {['brake','clutch'].map(key => <button className={'btn '+(state?.pedals?.[key] ? 'border-amber-500 text-amber-200' : '')} key={key} aria-pressed={Boolean(state?.pedals?.[key])} disabled={!running || controlsOff} onClick={() => pedal(key)}>{label(key)}: {state?.pedals?.[key] ? 'Pressed' : 'Released'}</button>)}
              </div>
            </div>
          </section>
          <section className="panel"><h2 className="font-semibold">Audit log</h2><p className="mt-1 text-sm text-slate-400">Verify the recorded session chain and checkpoint.</p>
            <button className="btn mt-3" disabled={!session || readOnly} onClick={() => verify(session.id)}>Check integrity</button>
            <Integrity value={shownIntegrity}/>
          </section>
          <Health run={run} disabled={readOnly}/>
        </div>
        <Timeline key={session?.id || 'initial'} events={state?.events} clockAt={state?.clock_at}/>
      </div>
      <section className="panel">
        <h2 className="font-semibold">Session history & reports</h2>
        <p className="mt-1 text-sm text-slate-400">Examiner review only. The prototype does not issue pass or fail decisions.</p>
        <div className="mt-3 flex flex-wrap gap-2"><input className="btn text-left" value={historyQuery} onChange={e => setHistoryQuery(e.target.value)} placeholder="Search candidate or session"/><select className="btn" value={historyStatus} onChange={e => setHistoryStatus(e.target.value)}><option value="">All states</option><option value="ended">Ended</option><option value="running">Running</option><option value="paused">Paused</option></select><button className="btn" disabled={readOnly} onClick={searchHistory}>Filter history</button></div>
        <div className="mt-3 flex flex-wrap gap-2">
          {(historyItems || state?.history)?.length ? (historyItems || state.history).map(item => <button key={item.id} className="btn" disabled={readOnly} onClick={() => history(item.id)}>{item.candidates?.length ? item.candidates.join(', ')+' · ' : ''}{idText(item.id)} · {label(item.status)} · {elapsed(item.elapsed_ms)}</button>) :
            <p className="text-sm text-slate-400">No recorded sessions yet.</p>}
        </div>
        {report && <article className="mt-4 rounded-xl border border-slate-800 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">Report: {idText(report.session?.id)}</h3><button className="btn" onClick={() => setReport(null)}>Close report</button></div>
          <p className="mt-1 text-sm text-slate-400">Started: {localTime(report.session?.started_at)} · Duration: {elapsed(report.session?.elapsed_ms)}{Number.isInteger(report.simulated_pedal_presses) ? ` · Simulated pedal presses: ${report.simulated_pedal_presses}` : ""}</p>
          <Integrity value={report.integrity}/>
          <div className="mt-3 flex flex-wrap gap-2"><a className="btn" href={'/api/report/'+encodeURIComponent(report.session.id)+'/download.json'}>Download JSON</a><a className="btn" href={'/api/report/'+encodeURIComponent(report.session.id)+'/download.pdf'}>Download PDF</a></div>
          <div className="mt-3"><Timeline key={report.session?.id} events={report.events}/></div>
        </article>}
      </section>
    </main>
  </>;
}
createRoot(document.getElementById('root')).render(<App/>);
