import React, { useState } from 'react'
import { indexDocs, search, compare } from './api.js'

const SAMPLE = [
  { id: 'd1', content: 'Reset your VPN token from the self-service portal under Security settings.', metadata: { dept: 'IT' } },
  { id: 'd2', content: 'Parental leave is 26 weeks of paid time off for new parents.', metadata: { dept: 'HR' } },
  { id: 'd3', content: 'VPN pricing tiers and enterprise licensing options are listed here.', metadata: { dept: 'IT' } },
]

export default function App() {
  const [indexed, setIndexed] = useState(false)
  const [query, setQuery] = useState('how do I reset my vpn token')
  const [mode, setMode] = useState('hybrid')
  const [fusion, setFusion] = useState('rrf')
  const [rerank, setRerank] = useState(true)
  const [res, setRes] = useState(null)
  const [cmp, setCmp] = useState(null)

  async function doIndex() { await indexDocs(SAMPLE); setIndexed(true) }
  async function doSearch() { setCmp(null); setRes(await search({ query, mode, fusion: { method: fusion }, rerank, k: 5 })) }
  async function doCompare() { setRes(null); setCmp(await compare({ query, fusion: { method: fusion }, rerank, k: 3 })) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Hybrid Search Engine</h1>
      <p style={S.sub}>BM25 + dense · RRF / weighted fusion · cross-encoder rerank · score breakdown</p>

      <section style={S.card}>
        <button style={S.btn} onClick={doIndex}>Index sample corpus</button>
        {indexed && <span style={S.note}>indexed {SAMPLE.length} docs</span>}
      </section>

      <section style={S.card}>
        <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={query} onChange={e => setQuery(e.target.value)}
                 onKeyDown={e => e.key === 'Enter' && doSearch()} placeholder="Search…" />
        </div>
        <div style={S.controls}>
          <label>mode:&nbsp;
            <select value={mode} onChange={e => setMode(e.target.value)}>
              <option>hybrid</option><option>dense</option><option>lexical</option>
            </select></label>
          <label>fusion:&nbsp;
            <select value={fusion} onChange={e => setFusion(e.target.value)}>
              <option>rrf</option><option>weighted</option>
            </select></label>
          <label><input type="checkbox" checked={rerank} onChange={e => setRerank(e.target.checked)} /> rerank</label>
          <button style={S.btn} onClick={doSearch}>Search</button>
          <button style={S.btnAlt} onClick={doCompare}>Compare all modes</button>
        </div>
      </section>

      {res?.guardrail && <div style={{ ...S.card, ...S.guard }}>🛡 {res.guardrail}</div>}
      {res?.results && <ResultList title={`${res.mode} (${res.fusion})`} rows={res.results} />}
      {cmp?.per_mode && Object.entries(cmp.per_mode).map(([m, rows]) =>
        <ResultList key={m} title={m} rows={rows} />)}
    </div>
  )
}

function ResultList({ title, rows }) {
  return (
    <section style={S.card}>
      <h3 style={S.h3}>{title}</h3>
      {rows.length === 0 && <p style={S.sub}>No results.</p>}
      {rows.map(r => (
        <div key={r.id} style={S.row}>
          <div>{r.content}</div>
          <div style={S.chips}>
            <span style={S.chip}>lex {r.score_lexical}</span>
            <span style={S.chip}>dense {r.score_dense}</span>
            <span style={S.chip}>fused {r.score_fused}</span>
            {r.score_rerank != null && <span style={{ ...S.chip, ...S.chipR }}>rerank {r.score_rerank}</span>}
          </div>
        </div>
      ))}
    </section>
  )
}

const S = {
  page: { maxWidth: 780, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 26, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h3: { fontSize: 15, marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  controls: { display: 'flex', gap: 14, alignItems: 'center', flexWrap: 'wrap', fontSize: 13 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#2563eb', color: '#fff', fontSize: 14, cursor: 'pointer' },
  btnAlt: { padding: '8px 16px', border: '1px solid #2563eb', borderRadius: 6, background: '#fff', color: '#2563eb', fontSize: 14, cursor: 'pointer' },
  note: { marginLeft: 10, color: '#15803d', fontSize: 13 },
  row: { borderBottom: '1px solid #f0f0f0', padding: '8px 0', fontSize: 14 },
  chips: { marginTop: 4, display: 'flex', gap: 6, flexWrap: 'wrap' },
  chip: { fontSize: 11, background: '#eef2ff', color: '#3730a3', borderRadius: 4, padding: '1px 6px' },
  chipR: { background: '#dcfce7', color: '#166534' },
  guard: { background: '#fef2f2', color: '#b91c1c' },
}
