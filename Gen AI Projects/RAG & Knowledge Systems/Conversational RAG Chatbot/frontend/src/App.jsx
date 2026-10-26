import React, { useState, useEffect, useRef } from 'react'
import { ingest, newSession, chat } from './api.js'

const SEED = [
  ['Refunds', 'The standard refund window is 30 days for all plans. Enterprise customers get a 90 day refund window and priority support.'],
  ['VPN', 'Reset your VPN token from the security portal under Settings.'],
]

export default function App() {
  const [sid, setSid] = useState(null)
  const [turns, setTurns] = useState([])     // {role, text, rewritten?, citations?, refused?, guardrail?}
  const [input, setInput] = useState('')
  const [showRewrite, setShowRewrite] = useState(true)
  const [ready, setReady] = useState(false)
  const endRef = useRef(null)

  useEffect(() => {
    (async () => {
      for (const [t, c] of SEED) await ingest(t, c)
      setSid((await newSession()).session_id)
      setReady(true)
    })()
  }, [])
  useEffect(() => endRef.current?.scrollIntoView({ behavior: 'smooth' }), [turns])

  async function send() {
    const msg = input.trim()
    if (!msg || !sid) return
    setInput('')
    setTurns(t => [...t, { role: 'user', text: msg }])
    const r = await chat(sid, msg)
    setTurns(t => [...t, {
      role: 'assistant', text: r.guardrail ? `🛡 ${r.guardrail}` : r.answer,
      rewritten: r.rewritten_query, citations: r.citations, refused: r.refused, guardrail: r.guardrail,
    }])
  }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Conversational RAG Chatbot</h1>
      <p style={S.sub}>Follow-up rewriting · hybrid retrieval · grounded citations · multi-turn guardrails</p>
      <label style={S.toggle}>
        <input type="checkbox" checked={showRewrite} onChange={e => setShowRewrite(e.target.checked)} /> show rewritten query
      </label>

      <div style={S.chat}>
        {turns.map((t, i) => (
          <div key={i} style={{ ...S.bubble, ...(t.role === 'user' ? S.user : S.bot),
                                 ...(t.guardrail ? S.guard : {}), ...(t.refused ? S.refusal : {}) }}>
            {showRewrite && t.rewritten && t.rewritten !== turns[i - 1]?.text &&
              <div style={S.rw}>↳ searched as: “{t.rewritten}”</div>}
            <div>{t.text}</div>
            {t.citations?.length > 0 && <div style={S.cites}>
              {t.citations.map(c => <span key={c.n} style={S.chip} title={c.snippet}>[{c.n}] {c.title}</span>)}
            </div>}
          </div>
        ))}
        <div ref={endRef} />
      </div>

      <div style={S.inputRow}>
        <input style={{ ...S.input, flex: 1 }} value={input} disabled={!ready}
               placeholder={ready ? 'Ask… (try "and for enterprise?" after the first answer)' : 'loading…'}
               onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} />
        <button style={S.btn} onClick={send} disabled={!ready}>Send</button>
      </div>
    </div>
  )
}

const S = {
  page: { maxWidth: 680, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  toggle: { fontSize: 12, color: '#555', display: 'block', marginBottom: 8 },
  chat: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 12, height: 420, overflowY: 'auto', background: '#fafafa' },
  bubble: { maxWidth: '82%', padding: '8px 12px', borderRadius: 12, margin: '6px 0', fontSize: 14, lineHeight: 1.4 },
  user: { marginLeft: 'auto', background: '#2563eb', color: '#fff' },
  bot: { background: '#fff', border: '1px solid #e2e2e2' },
  guard: { background: '#fef2f2', color: '#b91c1c', border: '1px solid #fecaca' },
  refusal: { background: '#fff7ed', color: '#9a3412' },
  rw: { fontSize: 11, opacity: 0.7, fontStyle: 'italic', marginBottom: 4 },
  cites: { marginTop: 6, display: 'flex', gap: 6, flexWrap: 'wrap' },
  chip: { fontSize: 11, background: '#eef2ff', color: '#3730a3', borderRadius: 4, padding: '1px 6px', cursor: 'help' },
  inputRow: { display: 'flex', gap: 8, marginTop: 12 },
  input: { padding: '10px 12px', border: '1px solid #ccc', borderRadius: 8, fontSize: 14, boxSizing: 'border-box' },
  btn: { padding: '10px 18px', border: 'none', borderRadius: 8, background: '#2563eb', color: '#fff', fontSize: 14, cursor: 'pointer' },
}
