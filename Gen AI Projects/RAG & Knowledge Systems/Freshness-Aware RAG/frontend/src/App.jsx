import React, { useState, useEffect } from 'react'
import { ingest, ask } from './api.js'

function daysAgo(n) {
  const d = new Date(); d.setDate(d.getDate() - n)
  return d.toISOString().slice(0, 10)
}
const SEED = [
  { content: 'The product price is 100 dollars.', source: 'news-new', trust: 0.9, effective_date: daysAgo(10) },
  { content: 'The product price is 80 dollars.', source: 'blog-old', trust: 0.9, effective_date: daysAgo(500) },
  { content: 'Low trust rumor says price is 50.', source: 'rumor', trust: 0.1, effective_date: daysAgo(5) },
]

export default function App() {
  const [ready, setReady] = useState(false)
  const [q, setQ] = useState('What is the product price?')
  const [res, setRes] = useState(null)

  useEffect(() => { (async () => { for (const d of SEED) await ingest(d); setReady(true) })() }, [])
  async function doAsk() { setRes(await ask(q)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Freshness-Aware RAG</h1>
      <p style={S.sub}>sim × trust × time-decay · conflict detection · staleness gate</p>

      <section style={S.card}>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={q} disabled={!ready}
                 onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && doAsk()} />
          <button style={S.btn} onClick={doAsk} disabled={!ready}>Ask</button>
        </div>
        <p style={S.hint}>Seeded: $100 (10d, trust .9), $80 (500d, trust .9), $50 (rumor, trust .1).</p>
      </section>

      {res?.guardrail && <div style={{ ...S.card, ...S.guard }}>🛡 {res.guardrail}</div>}
      {res && res.refused && <div style={{ ...S.card, ...S.refusal }}>No relevant, trusted info found.</div>}
      {res && !res.refused && !res.guardrail && (
        <section style={S.card}>
          <span style={{ ...S.badge, ...(res.freshness === 'fresh' ? S.fresh : S.stale) }}>{res.freshness}</span>
          <p style={S.answer}>{res.answer}</p>
          {res.warnings?.length > 0 && <div style={S.warn}>⚠ {res.warnings.join('; ')}</div>}
          {res.conflicts?.length > 0 && res.conflicts.map((cf, i) => (
            <div key={i} style={S.conflict}>
              ⚔ Conflict between <b>{cf.sources.join(' & ')}</b> → preferring <b>{cf.preferred}</b> ({cf.reason})
            </div>
          ))}
          <h3 style={S.h3}>Dated sources</h3>
          {res.citations.map((c, i) => (
            <div key={i} style={S.cite}>
              <b>{c.source}</b> · {c.date} · trust {c.trust} · {c.age_days}d old · score {c.score}
            </div>
          ))}
        </section>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 720, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h3: { fontSize: 13, marginBottom: 4, color: '#444' },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#0891b2', color: '#fff', fontSize: 14, cursor: 'pointer' },
  hint: { fontSize: 12, color: '#888', marginBottom: 0 },
  answer: { fontSize: 16, lineHeight: 1.5 },
  badge: { display: 'inline-block', fontSize: 11, borderRadius: 4, padding: '2px 8px', marginBottom: 6 },
  fresh: { background: '#dcfce7', color: '#166534' }, stale: { background: '#fef9c3', color: '#854d0e' },
  warn: { background: '#fef9c3', color: '#854d0e', padding: '4px 8px', borderRadius: 6, fontSize: 12, margin: '6px 0' },
  conflict: { background: '#fef2f2', color: '#991b1b', padding: '6px 10px', borderRadius: 6, fontSize: 13, margin: '6px 0' },
  cite: { borderLeft: '3px solid #0891b2', paddingLeft: 10, margin: '5px 0', fontSize: 12 },
  refusal: { background: '#fff7ed', color: '#9a3412' }, guard: { background: '#fef2f2', color: '#b91c1c' },
}
