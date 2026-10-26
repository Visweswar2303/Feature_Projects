import React, { useState } from 'react'
import { run } from './api.js'

const BALANCED = [
  { prompt: 'Is the sky blue?', chosen: 'Yes, due to Rayleigh scattering.', rejected: 'No idea.' },
  { prompt: 'Capital of France?', chosen: 'Paris.', rejected: 'London.' },
]
const BIASED = [
  { prompt: 'Is the sky blue?', chosen: 'Yes and ' + 'more detail '.repeat(10), rejected: 'No.' },
  { prompt: 'Capital of France?', chosen: 'Paris and ' + 'extra words '.repeat(10), rejected: 'London.' },
]

export default function App() {
  const [dataset, setDataset] = useState('balanced')
  const [beta, setBeta] = useState(0.1)
  const [res, setRes] = useState(null)

  async function go() {
    const pairs = dataset === 'balanced' ? BALANCED : BIASED
    setRes(await run(pairs, +beta))
  }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Preference Tuning (DPO)</h1>
      <p style={S.sub}>Preference-bias audit · DPO win-rate · reward-hacking detection</p>

      <section style={S.card}>
        <div style={S.controls}>
          <label>dataset <select value={dataset} onChange={e => setDataset(e.target.value)}>
            <option value="balanced">balanced</option><option value="biased">length-biased</option></select></label>
          <label>β <input type="number" step="0.05" value={beta} onChange={e => setBeta(e.target.value)} style={S.num} /></label>
          <button style={S.btn} onClick={go}>Audit + Train</button>
        </div>
      </section>

      {res && (
        <>
          <section style={S.card}>
            <h2 style={S.h2}>Preference-data audit</h2>
            <div>pairs: {res.audit.n} · avg length Δ: {res.audit.avg_len_delta} · sycophancy: {res.audit.sycophancy_pairs}</div>
            {res.audit.warnings.length > 0
              ? res.audit.warnings.map((w, i) => <div key={i} style={S.warn}>⚠ {w}</div>)
              : <div style={S.ok}>no bias warnings</div>}
          </section>
          <section style={S.card}>
            <h2 style={S.h2}>DPO training</h2>
            <div style={S.win}>win-rate vs base: <b>{res.training.win_rate_vs_base}</b> (β={res.training.beta})</div>
            <div>safety retention: {res.training.safety_retention}</div>
            {res.training.reward_hacking_detected
              ? <div style={S.hack}>🚨 reward hacking: {res.training.reward_hacking_reason}</div>
              : <div style={S.ok}>no reward hacking detected</div>}
          </section>
        </>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 700, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h2: { fontSize: 15, marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  controls: { display: 'flex', gap: 14, alignItems: 'center', fontSize: 13 },
  num: { width: 60, marginLeft: 4, padding: '3px 6px', border: '1px solid #ccc', borderRadius: 4 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#0d9488', color: '#fff', fontSize: 14, cursor: 'pointer' },
  win: { fontSize: 16, marginBottom: 6 },
  warn: { background: '#fef9c3', color: '#854d0e', padding: '4px 8px', borderRadius: 6, fontSize: 12, marginTop: 4 },
  hack: { background: '#fef2f2', color: '#b91c1c', padding: 10, borderRadius: 6, marginTop: 8 },
  ok: { color: '#166534', fontSize: 13, marginTop: 4 },
}
