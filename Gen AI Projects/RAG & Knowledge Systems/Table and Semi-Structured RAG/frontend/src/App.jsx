import React, { useState, useEffect } from 'react'
import { ingest, ask } from './api.js'

const TABLE = {
  name: 'Q3 Revenue', caption: 'Q3 revenue by region',
  columns: ['region', 'revenue'],
  rows: [['North', 120], ['South', 200], ['East', 150], ['West', 90]],
}
const EXAMPLES = ['What is the total revenue?', 'Which region has the highest revenue?', 'What is the average revenue?']

export default function App() {
  const [ready, setReady] = useState(false)
  const [q, setQ] = useState(EXAMPLES[0])
  const [res, setRes] = useState(null)
  const [showSql, setShowSql] = useState(true)

  useEffect(() => { ingest(TABLE).then(() => setReady(true)) }, [])
  async function doAsk() { setRes(await ask(q)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Table & Semi-Structured RAG</h1>
      <p style={S.sub}>Find table → text-to-SQL → <b>execute</b> (numbers come from SQLite, not the model)</p>

      <section style={S.card}>
        <h2 style={S.h2}>Table: {TABLE.name}</h2>
        <table style={S.table}>
          <thead><tr>{TABLE.columns.map(c => <th key={c} style={S.th}>{c}</th>)}</tr></thead>
          <tbody>{TABLE.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} style={S.td}>{v}</td>)}</tr>)}</tbody>
        </table>
      </section>

      <section style={S.card}>
        <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={q} disabled={!ready}
                 onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && doAsk()} />
          <button style={S.btn} onClick={doAsk} disabled={!ready}>Ask</button>
        </div>
        <div style={{ fontSize: 12 }}>
          {EXAMPLES.map(ex => <button key={ex} style={S.ex} onClick={() => { setQ(ex) }}>{ex}</button>)}
        </div>
        <label style={{ fontSize: 12, color: '#555', display: 'block', marginTop: 8 }}>
          <input type="checkbox" checked={showSql} onChange={e => setShowSql(e.target.checked)} /> show SQL
        </label>

        {res?.guardrail && <div style={{ ...S.box, ...S.guard }}>🛡 {res.guardrail}</div>}
        {res && res.refused && <div style={{ ...S.box, ...S.refusal }}>{res.answer}</div>}
        {res && !res.refused && !res.guardrail && (
          <div style={{ marginTop: 10 }}>
            <div style={S.answer}>{res.answer}</div>
            {showSql && <pre style={S.sql}>{res.sql}</pre>}
            {res.result && (
              <table style={S.table}>
                <thead><tr>{res.result.columns.map(c => <th key={c} style={S.th}>{c}</th>)}</tr></thead>
                <tbody>{res.result.rows.map((r, i) =>
                  <tr key={i}>{r.map((v, j) => <td key={j} style={S.td}>{String(v)}</td>)}</tr>)}</tbody>
              </table>
            )}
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
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#ca8a04', color: '#fff', fontSize: 14, cursor: 'pointer' },
  ex: { marginRight: 6, marginBottom: 4, padding: '3px 8px', border: '1px solid #e5e5e5', borderRadius: 12, background: '#fafafa', cursor: 'pointer', fontSize: 11 },
  table: { borderCollapse: 'collapse', marginTop: 8, fontSize: 13 },
  th: { border: '1px solid #e2e2e2', padding: '4px 10px', background: '#fef9c3', textAlign: 'left' },
  td: { border: '1px solid #e2e2e2', padding: '4px 10px' },
  answer: { fontSize: 16, fontWeight: 600, color: '#854d0e' },
  sql: { background: '#1e293b', color: '#e2e8f0', padding: 8, borderRadius: 6, fontSize: 12, overflowX: 'auto', marginTop: 8 },
  box: { marginTop: 10, padding: 10, borderRadius: 6, fontSize: 14 },
  refusal: { background: '#fff7ed', color: '#9a3412' }, guard: { background: '#fef2f2', color: '#b91c1c' },
}
