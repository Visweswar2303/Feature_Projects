import React, { useState, useEffect } from 'react'
import { indexDocs, search, compare } from './api.js'

const SEED = [
  { title: 'Photosynthesis', content: 'Plants convert sunlight, water and carbon dioxide into glucose and oxygen during photosynthesis.' },
  { title: 'Water cycle', content: 'Evaporation, condensation and precipitation move water through the environment.' },
  { title: 'Mitosis', content: 'Cells divide into two identical daughter cells during mitosis.' },
]
const TRANSFORMS = ['none', 'hyde', 'multiquery', 'stepback', 'decompose']

export default function App() {
  const [ready, setReady] = useState(false)
  const [query, setQuery] = useState('how do plants make food from light?')
  const [transform, setTransform] = useState('hyde')
  const [res, setRes] = useState(null)
  const [cmp, setCmp] = useState(null)

  useEffect(() => { indexDocs(SEED).then(() => setReady(true)) }, [])

  async function doSearch() { setCmp(null); setRes(await search(query, transform)) }
  async function doCompare() { setRes(null); setCmp(await compare(query)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>HyDE & Query-Transform RAG</h1>
      <p style={S.sub}>HyDE · multi-query · step-back · decompose — see how each transforms the query</p>

      <section style={S.card}>
        <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={query} disabled={!ready}
                 onChange={e => setQuery(e.target.value)} onKeyDown={e => e.key === 'Enter' && doSearch()} />
        </div>
        <div style={S.controls}>
          <label>transform:&nbsp;
            <select value={transform} onChange={e => setTransform(e.target.value)}>
              {TRANSFORMS.map(t => <option key={t}>{t}</option>)}
            </select></label>
          <button style={S.btn} onClick={doSearch} disabled={!ready}>Search</button>
          <button style={S.btnAlt} onClick={doCompare} disabled={!ready}>Compare all</button>
        </div>
      </section>

      {res?.guardrail && <div style={{ ...S.card, ...S.guard }}>🛡 {res.guardrail}</div>}
      {res && !res.guardrail && (
        <section style={S.card}>
          <h3 style={S.h3}>Transform: {res.transform}</h3>
          <Artifacts a={res.artifacts} />
          <h3 style={S.h3}>Retrieved (real docs — HyDE doc never appears here)</h3>
          {res.results.map(r => (
            <div key={r.id} style={S.row}><b>{r.title}</b> <span style={S.score}>score {r.score}</span>
              <div style={S.snip}>{r.content}</div></div>
          ))}
        </section>
      )}

      {cmp && (
        <section style={S.card}>
          <h3 style={S.h3}>Compare</h3>
          {Object.entries(cmp.per_transform).map(([t, v]) => (
            <div key={t} style={S.cmpRow}>
              <b>{t}</b> → top: {v.top_titles.join(', ')}
              <Artifacts a={v.artifacts} compact />
            </div>
          ))}
        </section>
      )}
    </div>
  )
}

function Artifacts({ a, compact }) {
  if (a.hypothetical_doc) return <Box label="hypothetical doc (retrieval key only)" compact={compact}>{a.hypothetical_doc}</Box>
  if (a.paraphrases) return <Box label="paraphrases" compact={compact}>{a.paraphrases.join(' · ')}</Box>
  if (a.stepback_question) return <Box label="step-back question" compact={compact}>{a.stepback_question}</Box>
  if (a.sub_questions) return <Box label="sub-questions" compact={compact}>{a.sub_questions.join(' · ')}</Box>
  return null
}
function Box({ label, children, compact }) {
  return <div style={{ ...S.art, ...(compact ? { fontSize: 11, marginTop: 4 } : {}) }}>
    <span style={S.artLabel}>{label}:</span> {children}
  </div>
}

const S = {
  page: { maxWidth: 780, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h3: { fontSize: 14, marginTop: 10, marginBottom: 4 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  controls: { display: 'flex', gap: 12, alignItems: 'center', fontSize: 13 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#db2777', color: '#fff', fontSize: 14, cursor: 'pointer' },
  btnAlt: { padding: '8px 16px', border: '1px solid #db2777', borderRadius: 6, background: '#fff', color: '#db2777', fontSize: 14, cursor: 'pointer' },
  row: { borderBottom: '1px solid #f0f0f0', padding: '6px 0', fontSize: 13 },
  snip: { color: '#555', fontSize: 12, marginTop: 2 }, score: { color: '#999', fontSize: 11 },
  art: { background: '#fdf2f8', borderRadius: 6, padding: 8, fontSize: 12, marginTop: 4 },
  artLabel: { color: '#9d174d', fontWeight: 600 },
  cmpRow: { borderBottom: '1px solid #f0f0f0', padding: '6px 0', fontSize: 13 },
  guard: { background: '#fef2f2', color: '#b91c1c' },
}
