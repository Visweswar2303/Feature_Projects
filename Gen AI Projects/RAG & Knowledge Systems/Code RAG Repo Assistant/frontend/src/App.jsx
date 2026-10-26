import React, { useState } from 'react'
import { ingest, ask, symbol } from './api.js'

const SAMPLE_PATH = 'auth/token.py'
const SAMPLE = `def validate_token(token):
    """Validate a JWT and return the user id."""
    API_KEY = "sk-abcdef0123456789abcdef"
    return decode(token, API_KEY)

def login(user):
    t = validate_token(user.token)
    return t`

export default function App() {
  const [path, setPath] = useState(SAMPLE_PATH)
  const [src, setSrc] = useState(SAMPLE)
  const [ingMsg, setIngMsg] = useState('')
  const [q, setQ] = useState('how does token validation work?')
  const [res, setRes] = useState(null)
  const [symName, setSymName] = useState('validate_token')
  const [sym, setSym] = useState(null)

  async function doIngest() { const r = await ingest(path, src); setIngMsg(`indexed ${r.symbols} symbols`) }
  async function doAsk() { setRes(await ask(q)) }
  async function doSym() { setSym(await symbol(symName)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Code RAG Repo Assistant</h1>
      <p style={S.sub}>AST symbol chunking · symbol/caller index · hybrid retrieval · secret redaction</p>

      <section style={S.card}>
        <h2 style={S.h2}>1 · Ingest code</h2>
        <input style={S.input} value={path} onChange={e => setPath(e.target.value)} />
        <textarea style={S.code} rows={8} value={src} onChange={e => setSrc(e.target.value)} />
        <button style={S.btn} onClick={doIngest}>Ingest (AST parse)</button>
        {ingMsg && <span style={S.note}>{ingMsg}</span>}
      </section>

      <section style={S.card}>
        <h2 style={S.h2}>2 · Ask</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1, marginBottom: 0 }} value={q}
                 onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && doAsk()} />
          <button style={S.btn} onClick={doAsk}>Ask</button>
        </div>
        {res?.guardrail && <div style={{ ...S.box, ...S.guard }}>🛡 {res.guardrail}</div>}
        {res && res.refused && <div style={{ ...S.box, ...S.refusal }}>No relevant code found.</div>}
        {res && !res.refused && !res.guardrail && (
          <div style={{ marginTop: 10 }}>
            {res.secrets_redacted > 0 && <div style={S.redact}>🔒 {res.secrets_redacted} secret(s) redacted</div>}
            <p style={S.answer}>{res.answer}</p>
            {res.citations.map(h => (
              <div key={h.n} style={S.cite}>
                <b>[{h.n}] {h.symbol}</b> — {h.path}:{h.line_start}-{h.line_end}
                <pre style={S.pre}>{h.snippet}</pre>
              </div>
            ))}
          </div>
        )}
      </section>

      <section style={S.card}>
        <h2 style={S.h2}>3 · Symbol lookup</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1, marginBottom: 0 }} value={symName}
                 onChange={e => setSymName(e.target.value)} onKeyDown={e => e.key === 'Enter' && doSym()} />
          <button style={S.btn} onClick={doSym}>Lookup</button>
        </div>
        {sym?.error && <div style={{ ...S.box, ...S.refusal }}>{sym.error}</div>}
        {sym && !sym.error && (
          <div style={S.box}>
            <b>Definitions:</b> {sym.definitions.map((d, i) => <span key={i}>{d.path}:{d.line_start} ({d.kind}) </span>)}
            <br /><b>Callers:</b> {sym.callers.length ? sym.callers.map((c, i) => <span key={i}>{c.path}:{c.line} </span>) : 'none'}
          </div>
        )}
      </section>
    </div>
  )
}

const S = {
  page: { maxWidth: 780, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 26, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h2: { fontSize: 15, marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  input: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box', marginBottom: 8 },
  code: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 12, fontFamily: 'monospace', boxSizing: 'border-box', marginBottom: 8 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#0f172a', color: '#fff', fontSize: 14, cursor: 'pointer' },
  note: { marginLeft: 10, color: '#15803d', fontSize: 13 },
  answer: { lineHeight: 1.5, fontSize: 14 },
  box: { marginTop: 10, padding: 10, borderRadius: 6, background: '#f8fafc', fontSize: 13 },
  cite: { borderLeft: '3px solid #0f172a', paddingLeft: 10, margin: '8px 0', fontSize: 12 },
  pre: { background: '#0f172a', color: '#e2e8f0', padding: 8, borderRadius: 6, overflowX: 'auto', fontSize: 11 },
  redact: { background: '#fef9c3', color: '#854d0e', padding: '4px 8px', borderRadius: 6, fontSize: 12, marginBottom: 6, display: 'inline-block' },
  refusal: { background: '#fff7ed', color: '#9a3412' }, guard: { background: '#fef2f2', color: '#b91c1c' },
}
