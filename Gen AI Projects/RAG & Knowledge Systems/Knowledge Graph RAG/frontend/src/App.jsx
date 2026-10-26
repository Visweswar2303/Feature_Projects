import React, { useState } from 'react'
import { ingest, ask } from './api.js'

const SAMPLE = 'Acme Corp acquired Beta Industries. Beta Industries owns Gamma Labs. Alice manages Gamma Labs. Bob founded Acme Corp.'

export default function App() {
  const [text, setText] = useState(SAMPLE)
  const [built, setBuilt] = useState(null)
  const [q, setQ] = useState('How is Acme Corp connected to Gamma Labs?')
  const [acl, setAcl] = useState(5)
  const [res, setRes] = useState(null)

  async function doIngest() { setRes(null); setBuilt(await ingest(text)) }
  async function doAsk() { setRes(await ask(q, acl)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Knowledge Graph RAG</h1>
      <p style={S.sub}>Triple extraction · entity linking · k-hop subgraph · relation-faithfulness + entity ACL</p>

      <section style={S.card}>
        <h2 style={S.h2}>1 · Build graph</h2>
        <textarea style={S.textarea} rows={4} value={text} onChange={e => setText(e.target.value)} />
        <button style={S.btn} onClick={doIngest}>Ingest</button>
        {built && <span style={S.note}>{built.nodes} nodes · {built.edges} edges</span>}
      </section>

      <section style={S.card}>
        <h2 style={S.h2}>2 · Ask (multi-hop)</h2>
        <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={q} onChange={e => setQ(e.target.value)}
                 onKeyDown={e => e.key === 'Enter' && doAsk()} />
          <button style={S.btn} onClick={doAsk}>Ask</button>
        </div>
        <label style={{ fontSize: 12, color: '#555' }}>access_level_max:&nbsp;
          <input type="number" min={1} max={5} value={acl} onChange={e => setAcl(+e.target.value)} style={{ width: 48 }} />
        </label>
      </section>

      {res?.guardrail && <div style={{ ...S.card, ...S.guard }}>🛡 {res.guardrail}</div>}
      {res && res.refused && <div style={{ ...S.card, ...S.refusal }}>{res.answer}</div>}
      {res && !res.refused && !res.guardrail && (
        <section style={S.card}>
          <h2 style={S.h2}>Answer</h2>
          <p style={S.answer}>{res.answer}</p>
          <h3 style={S.h3}>Linked entities</h3>
          <div style={S.chips}>{res.entities.map(e => <span key={e} style={S.chip}>{e}</span>)}</div>
          <h3 style={S.h3}>Verified relations (evidence-backed)</h3>
          {res.relations.map((r, i) => (
            <div key={i} style={S.edge}>
              <b>{r.subject}</b> —<i>{r.relation}</i>→ <b>{r.object}</b>
              <div style={S.ev}>“{r.evidence}”</div>
            </div>
          ))}
        </section>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 760, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 26, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  h2: { fontSize: 16, marginTop: 0 }, h3: { fontSize: 13, marginBottom: 4, color: '#444' },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  textarea: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box', marginBottom: 8 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#7c3aed', color: '#fff', fontSize: 14, cursor: 'pointer' },
  note: { marginLeft: 10, color: '#15803d', fontSize: 13 },
  answer: { lineHeight: 1.5, fontSize: 15 },
  chips: { display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 8 },
  chip: { fontSize: 12, background: '#f3e8ff', color: '#6b21a8', borderRadius: 4, padding: '2px 8px' },
  edge: { borderLeft: '3px solid #7c3aed', paddingLeft: 10, margin: '6px 0', fontSize: 13 },
  ev: { color: '#666', fontStyle: 'italic', fontSize: 12, marginTop: 2 },
  refusal: { background: '#fff7ed', color: '#9a3412' },
  guard: { background: '#fef2f2', color: '#b91c1c' },
}
