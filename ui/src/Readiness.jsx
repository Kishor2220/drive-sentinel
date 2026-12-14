import React, {useEffect, useState} from 'react';
import {request} from './api.js';

export function Readiness() {
  const [result,setResult] = useState(null);
  const [error,setError] = useState('');
  const [revision,refresh] = useState(0);
  useEffect(() => {
    let current = true;
    setResult(null);
    setError('');
    request('/api/readiness').then(value => {
      if (current) setResult(value);
    }).catch(() => {
      if (current) setError('Readiness unavailable. Check the local connection and examiner login.');
    });
    return () => { current = false; };
  },[revision]);
  return <section className="panel"><div className="panel-title"><h2>Pre-test readiness</h2>
    <button onClick={()=>refresh(v=>v+1)}>Check again</button></div>
    <p role="status">{error || (result ? (result.ready ? 'Required checks passed at refresh.' : 'Resolve the required checks below.') : 'Checking local prerequisites…')}</p>
    {result && <ul className="rules">{result.checks.map(item=><li key={item.name}>
      <span className={'status '+(item.ok?'good':'warn')}>{item.ok?'Available':item.required?'Required':'Optional'}</span>
      <strong>{item.name}</strong> {!item.ok && item.guidance}</li>)}</ul>}</section>;
}
