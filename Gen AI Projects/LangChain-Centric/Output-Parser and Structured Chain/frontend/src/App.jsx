import React, { useState, useEffect } from 'react'
import { schemas, extract } from './api.js'

const EXAMPLES = {
  Invoice: 'Invoice from Acme Corp for $1,250.00',
  Person: 'My name is Alice and I am 30 years old',
}

export default function App() {
  const [sch, setSch] = useState({})
  const [schema, setSchema] = useState('Invoice')
  const [text, setText] = useState(EXAMPLES.Invoice)
  const [res, setRes] = useState(null)

  useEffect(() => { schemas().then(setSch) }, [])
  useEffect(() => { setText(EXAMPLES[schema] || '') }, [schema])
  async function doExtract() { setRes(await extract(text, schema)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Output-Parser & Structured Chain</h1>
      <p style={S.sub}>Schema-constrained extraction · validation · bounded auto-fix</p>

      <section style={S.card}>
        <label style={S.lbl}>target schema:&nbsp;
          <select value={schema} onChange={e => setSchema(e.target.value)}>
            {Object.keys(sch).map(s => <option key={s}>{s}</option>)}
          </select>
          {sch[schema] && <code style={S.fields}> fields: {sch[schema].join(', ')}</code>}
        </label>
        <textarea style={S.textarea} rows={3} value={text} onChange={e => setText(e.target.value)} />
        <button style={S.btn} onClick={doExtract}>Extract</button>
      </section>

      {res && (
        <section style={S.card}>
          {res.error ? <div style={S.err}>Error: {res.error}</div> : (
            <>
              <span style={{ ...S.badge, ...(res.valid ? S.ok : S.bad) }}>
                {res.valid ? 'valid' : 'invalid'}
              </span>
              <span style={S.repairs}>repairs: {res.repairs}</span>
              {res.valid
                ? <pre style={S.out}>{JSON.stringify(res.output, null, 2)}</pre>
                : <div style={S.errBox}>Could not produce a valid object. {res.error}</div>}
            </>
          )}
        </section>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 680, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  lbl: { fontSize: 13, display: 'block', marginBottom: 8 }, fields: { fontSize: 11, color: '#64748b' },
  textarea: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box', marginBottom: 8 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#9333ea', color: '#fff', fontSize: 14, cursor: 'pointer' },
  badge: { display: 'inline-block', fontSize: 11, borderRadius: 4, padding: '2px 8px' },
  ok: { background: '#dcfce7', color: '#166534' }, bad: { background: '#fef2f2', color: '#b91c1c' },
  repairs: { fontSize: 12, color: '#888', marginLeft: 8 },
  out: { background: '#0f172a', color: '#e2e8f0', padding: 12, borderRadius: 6, fontSize: 13, marginTop: 8 },
  errBox: { background: '#fff7ed', color: '#9a3412', padding: 10, borderRadius: 6, fontSize: 13, marginTop: 8 },
  err: { color: '#b91c1c' },
}
