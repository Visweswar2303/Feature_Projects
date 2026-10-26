import React, { useState } from 'react'
import { ingest, query } from './api.js'

const TENANTS = [
  { label: 'Acme (key-acme)', key: 'key-acme' },
  { label: 'Globex (key-globex)', key: 'key-globex' },
]

export default function App() {
  const [apiKey, setApiKey] = useState(TENANTS[0].key)
  const [docTitle, setDocTitle] = useState('Acme Secret')
  const [docContent, setDocContent] = useState('Project Falcon launches in March with a budget of five million dollars.')
  const [ingestMsg, setIngestMsg] = useState('')
  const [q, setQ] = useState('When does Project Falcon launch?')
  const [res, setRes] = useState(null)

  async function doIngest() {
    const r = await ingest(apiKey, docTitle, docContent)
    setIngestMsg(r.error || r.guardrail || `indexed for ${r.tenant_id}`)
  }
  async function doQuery() { setRes(await query(apiKey, q)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Multi-Tenant RAG</h1>
      <p style={S.sub}>Tenant from API key · mandatory server-side isolation · cross-tenant leakage blocked</p>

      <section style={S.card}>
        <label style={S.lbl}>Acting as tenant:&nbsp;
          <select value={apiKey} onChange={e => setApiKey(e.target.value)}>
            {TENANTS.map(t => <option key={t.key} value={t.key}>{t.label}</option>)}
          </select>
        </label>
        <p style={S.hint}>Try: ingest as Acme, then switch to Globex and ask about "Project Falcon" — it won't leak.</p>
      </section>

      <section style={S.card}>
        <h2 style={S.h2}>Ingest (into current tenant)</h2>
        <input style={S.input} value={docTitle} onChange={e => setDocTitle(e.target.value)} />
        <textarea style={S.textarea} rows={2} value={docContent} onChange={e => setDocContent(e.target.value)} />
        <button style={S.btn} onClick={doIngest}>Ingest</button>
        {ingestMsg && <span style={S.note}>{ingestMsg}</span>}
      </section>

      <section style={S.card}>
        <h2 style={S.h2}>Query (current tenant only)</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1, marginBottom: 0 }} value={q}
                 onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && doQuery()} />
          <button style={S.btn} onClick={doQuery}>Query</button>
        </div>
        {res?.error && <div style={{ ...S.box, ...S.err }}>{res.error}</div>}
        {res?.guardrail && <div style={{ ...S.box, ...S.guard }}>🛡 {res.guardrail}</div>}
        {res && res.refused && <div style={{ ...S.box, ...S.refusal }}>Not found in <b>{res.tenant_id}</b>'s data.</div>}
        {res && !res.refused && !res.error && !res.guardrail && (
          <div style={S.box}>
            <div style={S.tag}>tenant: {res.tenant_id}</div>
            <p>{res.answer}</p>
            {res.citations.map(c => <div key={c.n} style={S.cite}><b>[{c.n}] {c.title}:</b> “{c.snippet}…”</div>)}
          </div>
        )}
      </section>
    </div>
  )
}

const S = {
  page: { maxWidth: 720, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 26, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h2: { fontSize: 15, marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  lbl: { fontSize: 14 }, hint: { fontSize: 12, color: '#888', marginBottom: 0 },
  input: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box', marginBottom: 8 },
  textarea: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box', marginBottom: 8 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#0d9488', color: '#fff', fontSize: 14, cursor: 'pointer' },
  note: { marginLeft: 10, color: '#15803d', fontSize: 13 },
  box: { marginTop: 10, padding: 10, borderRadius: 6, background: '#f8fafc', fontSize: 14 },
  tag: { display: 'inline-block', fontSize: 11, background: '#ccfbf1', color: '#115e59', borderRadius: 4, padding: '1px 6px', marginBottom: 6 },
  cite: { borderLeft: '3px solid #0d9488', paddingLeft: 8, margin: '6px 0', fontSize: 12 },
  refusal: { background: '#fff7ed', color: '#9a3412' }, err: { background: '#fef2f2', color: '#b91c1c' },
  guard: { background: '#fef2f2', color: '#b91c1c' },
}
