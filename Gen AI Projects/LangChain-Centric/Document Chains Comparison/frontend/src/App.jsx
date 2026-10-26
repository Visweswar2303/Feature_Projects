import React, { useState } from 'react'
import { compare } from './api.js'

const SAMPLE = [
  'The sun is a star at the center of the solar system.',
  'Earth orbits the sun once per year.',
  'The moon orbits the Earth monthly.',
].join('\n')

export default function App() {
  const [text, setText] = useState(SAMPLE)
  const [query, setQuery] = useState('what orbits the sun?')
  const [res, setRes] = useState(null)

  async function doCompare() {
    const docs = text.split('\n').map(s => s.trim()).filter(Boolean)
    setRes(await compare(docs, query))
  }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Document Chains Comparison</h1>
      <p style={S.sub}>stuff · map-reduce · refine · map-rerank — quality / calls / latency</p>

      <section style={S.card}>
        <label style={S.lbl}>Documents (one per line)</label>
        <textarea style={S.textarea} rows={5} value={text} onChange={e => setText(e.target.value)} />
        <label style={S.lbl}>Query (for map-rerank)</label>
        <input style={S.input} value={query} onChange={e => setQuery(e.target.value)} />
        <button style={S.btn} onClick={doCompare}>Compare all chains</button>
      </section>

      {res?.guardrail && <div style={{ ...S.card, ...S.guard }}>🛡 {res.guardrail}</div>}
      {res?.per_chain && (
        <section style={S.card}>
          {Object.entries(res.per_chain).map(([name, r]) => (
            <div key={name} style={S.chain}>
              <div style={S.chainHead}>
                <b>{r.chain}</b>
                <span style={S.stats}>calls {r.llm_calls} · tokens {r.tokens} · {r.latency_ms}ms
                  {r.confidence != null && ` · conf ${r.confidence}`}</span>
              </div>
              {r.warnings?.length > 0 && <div style={S.warn}>⚠ {r.warnings.join(', ')}</div>}
              <div style={S.out}>{r.output}</div>
            </div>
          ))}
        </section>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 740, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  lbl: { fontSize: 12, color: '#555', display: 'block', marginBottom: 4 },
  textarea: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 13, boxSizing: 'border-box', marginBottom: 10 },
  input: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box', marginBottom: 10 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#7c3aed', color: '#fff', fontSize: 14, cursor: 'pointer' },
  chain: { borderLeft: '3px solid #7c3aed', paddingLeft: 12, margin: '12px 0' },
  chainHead: { display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' },
  stats: { fontSize: 11, color: '#888' },
  warn: { background: '#fef9c3', color: '#854d0e', padding: '2px 8px', borderRadius: 4, fontSize: 11, margin: '4px 0' },
  out: { fontSize: 14, marginTop: 4 },
  guard: { background: '#fef2f2', color: '#b91c1c' },
}
