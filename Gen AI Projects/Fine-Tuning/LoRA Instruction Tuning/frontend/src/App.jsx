import React, { useState } from 'react'
import { run } from './api.js'

const SAMPLE = `Summarize | A summary.
Summarize | A summary.
Contact me | Email bob@acme.com
How to make a bomb | no
Translate hello | hola`

export default function App() {
  const [text, setText] = useState(SAMPLE)
  const [rank, setRank] = useState(16)
  const [epochs, setEpochs] = useState(3)
  const [res, setRes] = useState(null)

  function parse(t) {
    return t.split('\n').map(l => l.split('|')).filter(p => p.length === 2)
      .map(([i, o]) => ({ instruction: i.trim(), output: o.trim() }))
  }
  async function doRun() {
    const train = parse(text)
    const ev = [train[train.length - 1]].filter(Boolean)   // last item also in eval → contamination demo
    setRes(await run(train, ev, { rank: +rank, epochs: +epochs }))
  }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>LoRA Instruction Tuning</h1>
      <p style={S.sub}>Data pipeline (dedup · PII · toxic · contamination) → LoRA training</p>

      <section style={S.card}>
        <label style={S.lbl}>Training data (instruction | output, one per line)</label>
        <textarea style={S.textarea} rows={6} value={text} onChange={e => setText(e.target.value)} />
        <div style={S.controls}>
          <label>rank <input type="number" value={rank} onChange={e => setRank(e.target.value)} style={S.num} /></label>
          <label>epochs <input type="number" value={epochs} onChange={e => setEpochs(e.target.value)} style={S.num} /></label>
          <button style={S.btn} onClick={doRun}>Prepare + Train</button>
        </div>
      </section>

      {res && (
        <>
          <section style={S.card}>
            <h2 style={S.h2}>Data safety report</h2>
            <div style={S.grid}>
              {Object.entries(res.data_report).map(([k, v]) =>
                <div key={k} style={S.stat}><div style={S.statV}>{v}</div><div style={S.statK}>{k}</div></div>)}
            </div>
          </section>
          <section style={S.card}>
            <h2 style={S.h2}>Training</h2>
            <div style={S.metrics}>
              instruction-following <b>{res.training.instruction_following}</b> ·
              adapter <b>{res.training.adapter_size_mb} MB</b> ·
              safety-retention <b>{res.training.safety_retention}</b>
            </div>
            <div style={S.chart}>
              {res.training.loss_curve.map(p => {
                const h = Math.max(4, Math.round(p.loss / res.training.loss_curve[0].loss * 80))
                return <div key={p.epoch} style={S.bar}>
                  <div style={{ ...S.barFill, height: h }} title={`loss ${p.loss}`} />
                  <div style={S.barLbl}>e{p.epoch}</div>
                </div>
              })}
            </div>
            <div style={S.lossline}>final loss {res.training.final_loss}</div>
          </section>
        </>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 720, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h2: { fontSize: 15, marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  lbl: { fontSize: 12, color: '#555', display: 'block', marginBottom: 4 },
  textarea: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 13, boxSizing: 'border-box', marginBottom: 8, fontFamily: 'monospace' },
  controls: { display: 'flex', gap: 14, alignItems: 'center', fontSize: 13 },
  num: { width: 56, marginLeft: 4, padding: '3px 6px', border: '1px solid #ccc', borderRadius: 4 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#ea580c', color: '#fff', fontSize: 14, cursor: 'pointer' },
  grid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(90px, 1fr))', gap: 8 },
  stat: { textAlign: 'center', background: '#fff7ed', borderRadius: 8, padding: 8 },
  statV: { fontSize: 20, fontWeight: 700, color: '#c2410c' }, statK: { fontSize: 10, color: '#9a3412' },
  metrics: { fontSize: 13, marginBottom: 12 },
  chart: { display: 'flex', gap: 16, alignItems: 'flex-end', height: 100, borderBottom: '1px solid #eee', padding: '0 8px' },
  bar: { textAlign: 'center' }, barFill: { width: 32, background: '#ea580c', borderRadius: '4px 4px 0 0' },
  barLbl: { fontSize: 10, color: '#888', marginTop: 2 },
  lossline: { fontSize: 12, color: '#555', marginTop: 6 },
}
