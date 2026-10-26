import React, { useState, useEffect } from 'react'
import { ask, schema } from './api.js'

const EXAMPLES = ['how many customers are there?', 'what is the total order amount?',
  'show me the paid orders', 'which customers are in the US?']

export default function App() {
  const [sch, setSch] = useState({})
  const [q, setQ] = useState(EXAMPLES[0])
  const [res, setRes] = useState(null)

  useEffect(() => { schema().then(setSch) }, [])
  async function doAsk() { setRes(await ask(q)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>SQL Agent (Text-to-SQL)</h1>
      <p style={S.sub}>Schema linking · text-to-SQL · read-only execution · self-correction</p>

      <section style={S.card}>
        <b style={{ fontSize: 13 }}>Schema (read-only)</b>
        {Object.entries(sch).map(([t, cols]) =>
          <div key={t} style={S.schema}><b>{t}</b>({cols.join(', ')})</div>)}
      </section>

      <section style={S.card}>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={q}
                 onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && doAsk()} />
          <button style={S.btn} onClick={doAsk}>Ask</button>
        </div>
        <div style={{ marginTop: 8 }}>
          {EXAMPLES.map(ex => <button key={ex} style={S.ex} onClick={() => setQ(ex)}>{ex}</button>)}
        </div>
      </section>

      {res?.guardrail && <div style={{ ...S.card, ...S.guard }}>🛡 {res.guardrail}</div>}
      {res && res.refused && <div style={{ ...S.card, ...S.refusal }}>{res.answer}</div>}
      {res && !res.refused && !res.guardrail && (
        <section style={S.card}>
          <div style={S.answer}>{res.answer}</div>
          <div style={S.tables}>tables used: {res.relevant_tables?.join(', ')} {res.repaired && '· self-corrected'}</div>
          <pre style={S.sql}>{res.sql}</pre>
          {res.result && (
            <table style={S.table}>
              <thead><tr>{res.result.columns.map(c => <th key={c} style={S.th}>{c}</th>)}</tr></thead>
              <tbody>{res.result.rows.map((r, i) =>
                <tr key={i}>{r.map((v, j) => <td key={j} style={S.td}>{String(v)}</td>)}</tr>)}</tbody>
            </table>
          )}
        </section>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 720, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  schema: { fontSize: 12, fontFamily: 'monospace', color: '#334155', marginTop: 4 },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#0369a1', color: '#fff', fontSize: 14, cursor: 'pointer' },
  ex: { marginRight: 6, marginBottom: 4, padding: '3px 8px', border: '1px solid #e5e5e5', borderRadius: 12, background: '#fafafa', cursor: 'pointer', fontSize: 11 },
  answer: { fontSize: 16, fontWeight: 600, color: '#0369a1' },
  tables: { fontSize: 11, color: '#888', margin: '4px 0' },
  sql: { background: '#1e293b', color: '#e2e8f0', padding: 8, borderRadius: 6, fontSize: 12, overflowX: 'auto' },
  table: { borderCollapse: 'collapse', marginTop: 8, fontSize: 13 },
  th: { border: '1px solid #e2e2e2', padding: '4px 10px', background: '#e0f2fe', textAlign: 'left' },
  td: { border: '1px solid #e2e2e2', padding: '4px 10px' },
  refusal: { background: '#fff7ed', color: '#9a3412' }, guard: { background: '#fef2f2', color: '#b91c1c' },
}
