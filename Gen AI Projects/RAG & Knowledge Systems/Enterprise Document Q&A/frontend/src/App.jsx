import React, { useState } from 'react'
import { ingest, query } from './api.js'

const SAMPLE = {
  title: 'HR Policy 2025',
  content:
    'Employees are entitled to 26 weeks of paid parental leave. Requests must be filed 30 days in advance. ' +
    'The leave applies to all full-time staff. Remote work is permitted up to three days per week with manager approval.',
  department: 'HR',
  access_level: 2,
}

export default function App() {
  const [docTitle, setDocTitle] = useState(SAMPLE.title)
  const [docContent, setDocContent] = useState(SAMPLE.content)
  const [ingestMsg, setIngestMsg] = useState('')
  const [question, setQuestion] = useState('What is the parental leave policy?')
  const [resp, setResp] = useState(null)
  const [loading, setLoading] = useState(false)
  const [showTrace, setShowTrace] = useState(false)

  async function handleIngest() {
    try {
      const r = await ingest({ ...SAMPLE, title: docTitle, content: docContent })
      setIngestMsg(`Indexed ${r.chunks_indexed} chunk(s) as ${r.document_id}`)
    } catch (e) { setIngestMsg(e.message) }
  }

  async function handleAsk() {
    setLoading(true); setResp(null)
    try { setResp(await query({ question })) }
    catch (e) { setResp({ error: e.message }) }
    finally { setLoading(false) }
  }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Enterprise Document Q&A</h1>
      <p style={S.sub}>Hybrid retrieval · cross-encoder rerank · grounded answers with guardrails</p>

      <section style={S.card}>
        <h2 style={S.h2}>1 · Ingest a document</h2>
        <input style={S.input} value={docTitle} onChange={e => setDocTitle(e.target.value)} placeholder="Title" />
        <textarea style={S.textarea} rows={4} value={docContent} onChange={e => setDocContent(e.target.value)} />
        <button style={S.btn} onClick={handleIngest}>Ingest</button>
        {ingestMsg && <span style={S.note}>{ingestMsg}</span>}
      </section>

      <section style={S.card}>
        <h2 style={S.h2}>2 · Ask</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={question}
                 onChange={e => setQuestion(e.target.value)}
                 onKeyDown={e => e.key === 'Enter' && handleAsk()} placeholder="Ask a question…" />
          <button style={S.btn} onClick={handleAsk} disabled={loading}>{loading ? '…' : 'Ask'}</button>
        </div>
      </section>

      {resp && <Answer resp={resp} showTrace={showTrace} setShowTrace={setShowTrace} />}
    </div>
  )
}

function Answer({ resp, showTrace, setShowTrace }) {
  if (resp.error) return <div style={{ ...S.card, color: '#b00' }}>Error: {resp.error}</div>
  if (resp.guardrail) return <div style={{ ...S.card, ...S.guard }}>🛡 Guardrail: {resp.guardrail}</div>
  if (resp.refused) return <div style={{ ...S.card, ...S.refusal }}>
    I couldn't find this in the knowledge base. Try rephrasing or broadening filters.
  </div>

  return (
    <section style={S.card}>
      <h2 style={S.h2}>Answer <span style={S.faith}>faithfulness {resp.faithfulness}</span></h2>
      <p style={S.answer}>{resp.answer}</p>

      {resp.citations?.length > 0 && (
        <div>
          <h3 style={S.h3}>Citations</h3>
          {resp.citations.map(c => (
            <div key={c.n} style={S.cite}>
              <b>[{c.n}]</b> {c.title} — p.{c.page}, {c.section}
              <div style={S.snippet}>“{c.snippet}”</div>
            </div>
          ))}
        </div>
      )}

      <button style={S.linkBtn} onClick={() => setShowTrace(v => !v)}>
        {showTrace ? 'Hide' : 'Show'} retrieval trace
      </button>
      {showTrace && (
        <table style={S.table}>
          <thead><tr><th>chunk</th><th>lexical</th><th>dense</th><th>fused</th><th>rerank</th></tr></thead>
          <tbody>
            {resp.retrieved.map(r => (
              <tr key={r.chunk_id}>
                <td>{r.chunk_id}</td><td>{r.score_lexical}</td><td>{r.score_dense}</td>
                <td>{r.score_fused}</td><td><b>{r.score_rerank}</b></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}

const S = {
  page: { maxWidth: 760, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 26, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  h2: { fontSize: 16, marginTop: 0 }, h3: { fontSize: 14, marginBottom: 6 },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, width: '100%', marginBottom: 8, boxSizing: 'border-box' },
  textarea: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, width: '100%', marginBottom: 8, boxSizing: 'border-box' },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#2563eb', color: '#fff', fontSize: 14, cursor: 'pointer' },
  linkBtn: { background: 'none', border: 'none', color: '#2563eb', cursor: 'pointer', padding: 0, marginTop: 12, fontSize: 13 },
  note: { marginLeft: 10, color: '#15803d', fontSize: 13 },
  answer: { lineHeight: 1.5, fontSize: 15 },
  faith: { fontSize: 12, fontWeight: 'normal', color: '#888', marginLeft: 8 },
  cite: { borderLeft: '3px solid #2563eb', paddingLeft: 10, margin: '8px 0', fontSize: 13 },
  snippet: { color: '#555', fontStyle: 'italic', marginTop: 2 },
  refusal: { background: '#fff7ed', color: '#9a3412' },
  guard: { background: '#fef2f2', color: '#b91c1c' },
  table: { width: '100%', borderCollapse: 'collapse', fontSize: 12, marginTop: 10 },
}
