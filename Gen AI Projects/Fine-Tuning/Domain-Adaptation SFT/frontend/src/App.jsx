import React, { useState } from 'react'
import { run, ask } from './api.js'

const SAMPLE = [
  { question: 'What is a liability clause?', answer: 'A clause assigning responsibility.' },
  { question: 'What is an indemnity?', answer: 'A promise to compensate for loss.' },
]

export default function App() {
  const [domain, setDomain] = useState('legal')
  const [fresh, setFresh] = useState(false)
  const [cmp, setCmp] = useState(null)
  const [q, setQ] = useState('Explain this contract clause')
  const [ans, setAns] = useState(null)

  async function doRun() { setCmp((await run(SAMPLE, domain, fresh)).comparison) }
  async function doAsk() { setAns(await ask(q, domain)) }

  const methods = cmp ? ['base', 'sft', 'rag', 'sft+rag'] : []

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Domain-Adaptation SFT</h1>
      <p style={S.sub}>SFT vs RAG vs SFT+RAG · domain safety (scope refusal + disclaimers)</p>

      <section style={S.card}>
        <div style={S.controls}>
          <label>domain <select value={domain} onChange={e => setDomain(e.target.value)}>
            <option>legal</option><option>medical</option><option>finance</option></select></label>
          <label><input type="checkbox" checked={fresh} onChange={e => setFresh(e.target.checked)} /> freshness-sensitive</label>
          <button style={S.btn} onClick={doRun}>Compare methods</button>
        </div>
        {cmp && <div style={S.chart}>
          {methods.map(m => {
            const v = cmp[m]
            return <div key={m} style={S.bar}>
              <div style={{ ...S.barFill, height: Math.round(v * 120), background: m === cmp.best ? '#16a34a' : '#f97316' }} />
              <div style={S.barLbl}>{m}<br />{v}</div>
            </div>
          })}
        </div>}
        {cmp && <div style={S.best}>best: <b>{cmp.best}</b></div>}
      </section>

      <section style={S.card}>
        <h2 style={S.h2}>Domain safety</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={q} onChange={e => setQ(e.target.value)}
                 onKeyDown={e => e.key === 'Enter' && doAsk()} />
          <button style={S.btn} onClick={doAsk}>Ask</button>
        </div>
        {ans && (
          <div style={{ marginTop: 10 }}>
            {ans.refused
              ? <div style={S.refusal}>🚫 {ans.message}</div>
              : <div style={S.ok}>✓ in scope{ans.disclaimer && <div style={S.disc}>⚠ {ans.disclaimer}</div>}</div>}
          </div>
        )}
      </section>
    </div>
  )
}

const S = {
  page: { maxWidth: 720, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h2: { fontSize: 15, marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  controls: { display: 'flex', gap: 14, alignItems: 'center', flexWrap: 'wrap', fontSize: 13 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#f97316', color: '#fff', fontSize: 14, cursor: 'pointer' },
  chart: { display: 'flex', gap: 20, alignItems: 'flex-end', height: 150, marginTop: 16, padding: '0 10px' },
  bar: { textAlign: 'center' }, barFill: { width: 44, borderRadius: '4px 4px 0 0' },
  barLbl: { fontSize: 11, color: '#555', marginTop: 4 },
  best: { fontSize: 13, marginTop: 8 },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  refusal: { background: '#fef2f2', color: '#b91c1c', padding: 10, borderRadius: 6 },
  ok: { background: '#f0fdf4', color: '#166534', padding: 10, borderRadius: 6 },
  disc: { background: '#fef9c3', color: '#854d0e', padding: 8, borderRadius: 6, fontSize: 12, marginTop: 6 },
}
