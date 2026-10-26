import React, { useState, useEffect } from 'react'
import { assist, health } from './api.js'

const EXAMPLES = ['what is 15 * (4 + 2)?', 'show me the orders', 'find the latest news', 'delete the orders table']

export default function App() {
  const [tools, setTools] = useState({})
  const [input, setInput] = useState(EXAMPLES[0])
  const [turns, setTurns] = useState([])
  const [pending, setPending] = useState(null)

  useEffect(() => { health().then(h => setTools(h.tools || {})) }, [])

  async function send(confirm = false) {
    const msg = input.trim(); if (!msg) return
    if (!confirm) setTurns(t => [...t, { role: 'user', text: msg }])
    const r = await assist(msg, confirm)
    if (r.pending_confirmation) { setPending(r.pending_confirmation); }
    setTurns(t => [...t, { role: 'assistant', ...r }])
    if (!r.pending_confirmation) setPending(null)
  }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Tool-Calling Assistant</h1>
      <p style={S.sub}>Typed tools · argument validation · allowlist · dangerous-action confirmation</p>

      <section style={S.card}>
        <b style={{ fontSize: 13 }}>Available tools</b>
        <div style={S.tools}>
          {Object.entries(tools).map(([n, t]) =>
            <span key={n} style={{ ...S.tool, ...(t.dangerous ? S.dangerous : {}) }} title={t.description}>
              {n}{t.dangerous ? ' ⚠' : ''}
            </span>)}
        </div>
      </section>

      <div style={S.chat}>
        {turns.map((t, i) => (
          <div key={i} style={{ ...S.bubble, ...(t.role === 'user' ? S.user : S.bot), ...(t.guardrail ? S.guard : {}) }}>
            <div>{t.guardrail ? `🛡 ${t.guardrail}` : t.answer || t.text}</div>
            {t.tool_calls?.length > 0 && t.tool_calls.map((tc, j) => (
              <pre key={j} style={S.trace}>{tc.tool}({JSON.stringify(tc.args)}) → {JSON.stringify(tc.result || tc.error)}</pre>
            ))}
            {t.pending_confirmation && (
              <div style={S.confirm}>
                Confirm <b>{t.pending_confirmation.tool}</b>?
                <button style={S.confirmBtn} onClick={() => send(true)}>Confirm</button>
                <button style={S.cancelBtn} onClick={() => setPending(null)}>Cancel</button>
              </div>
            )}
          </div>
        ))}
      </div>

      <div style={S.inputRow}>
        <input style={{ ...S.input, flex: 1 }} value={input}
               onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} />
        <button style={S.btn} onClick={() => send()}>Send</button>
      </div>
      <div style={{ marginTop: 8 }}>
        {EXAMPLES.map(ex => <button key={ex} style={S.ex} onClick={() => setInput(ex)}>{ex}</button>)}
      </div>
    </div>
  )
}

const S = {
  page: { maxWidth: 680, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 12, marginTop: 12, background: '#fff' },
  tools: { display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 6 },
  tool: { fontSize: 12, background: '#eef2ff', color: '#3730a3', borderRadius: 4, padding: '2px 8px', cursor: 'help' },
  dangerous: { background: '#fef2f2', color: '#b91c1c' },
  chat: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 12, minHeight: 240, marginTop: 12, background: '#fafafa' },
  bubble: { maxWidth: '85%', padding: '8px 12px', borderRadius: 12, margin: '6px 0', fontSize: 14 },
  user: { marginLeft: 'auto', background: '#4f46e5', color: '#fff' }, bot: { background: '#fff', border: '1px solid #e2e2e2' },
  guard: { background: '#fef2f2', color: '#b91c1c', border: '1px solid #fecaca' },
  trace: { background: '#0f172a', color: '#a5f3fc', padding: 6, borderRadius: 4, fontSize: 11, marginTop: 6, overflowX: 'auto' },
  confirm: { marginTop: 8, fontSize: 13 },
  confirmBtn: { marginLeft: 8, padding: '3px 10px', border: 'none', borderRadius: 4, background: '#dc2626', color: '#fff', cursor: 'pointer' },
  cancelBtn: { marginLeft: 6, padding: '3px 10px', border: '1px solid #ccc', borderRadius: 4, background: '#fff', cursor: 'pointer' },
  inputRow: { display: 'flex', gap: 8, marginTop: 12 },
  input: { padding: '10px 12px', border: '1px solid #ccc', borderRadius: 8, fontSize: 14, boxSizing: 'border-box' },
  btn: { padding: '10px 18px', border: 'none', borderRadius: 8, background: '#4f46e5', color: '#fff', fontSize: 14, cursor: 'pointer' },
  ex: { marginRight: 6, marginBottom: 4, padding: '3px 8px', border: '1px solid #e5e5e5', borderRadius: 12, background: '#fafafa', cursor: 'pointer', fontSize: 11 },
}
