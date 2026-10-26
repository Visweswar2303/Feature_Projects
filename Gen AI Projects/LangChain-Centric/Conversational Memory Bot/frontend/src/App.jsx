import React, { useState, useEffect } from 'react'
import { newSession, chat } from './api.js'

const MODES = ['buffer', 'summary', 'entity', 'vector']

export default function App() {
  const [sid, setSid] = useState(null)
  const [mode, setMode] = useState('buffer')
  const [input, setInput] = useState('my name is Alice and my city is Paris')
  const [turns, setTurns] = useState([])
  const [last, setLast] = useState(null)

  useEffect(() => { newSession().then(s => setSid(s.session_id)) }, [])

  async function send() {
    const msg = input.trim(); if (!msg || !sid) return
    setInput('')
    setTurns(t => [...t, { role: 'user', text: msg }])
    const r = await chat(sid, msg, mode)
    setLast(r)
    setTurns(t => [...t, { role: 'assistant', text: r.guardrail ? `🛡 ${r.guardrail}` : r.answer, guardrail: r.guardrail }])
  }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Conversational Memory Bot</h1>
      <p style={S.sub}>Compare memory strategies: buffer · summary · entity · vector</p>

      <section style={S.card}>
        <label style={{ fontSize: 13 }}>memory mode:&nbsp;
          <select value={mode} onChange={e => setMode(e.target.value)}>
            {MODES.map(m => <option key={m}>{m}</option>)}
          </select>
        </label>
      </section>

      <div style={S.cols}>
        <div style={S.chat}>
          {turns.map((t, i) => (
            <div key={i} style={{ ...S.bubble, ...(t.role === 'user' ? S.user : S.bot), ...(t.guardrail ? S.guard : {}) }}>
              {t.text}
            </div>
          ))}
        </div>
        <div style={S.inspector}>
          <b style={{ fontSize: 12 }}>Memory inspector</b>
          {last && !last.guardrail && (
            <>
              <div style={S.meta}>mode: {last.mode} · {last.tokens} tokens</div>
              <pre style={S.mem}>{last.memory_used}</pre>
              {Object.keys(last.entities || {}).length > 0 &&
                <div style={S.ents}>entities: {JSON.stringify(last.entities)}</div>}
            </>
          )}
        </div>
      </div>

      <div style={S.inputRow}>
        <input style={{ ...S.input, flex: 1 }} value={input} disabled={!sid}
               onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} />
        <button style={S.btn} onClick={send} disabled={!sid}>Send</button>
      </div>
    </div>
  )
}

const S = {
  page: { maxWidth: 820, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 12, marginTop: 12, background: '#fff' },
  cols: { display: 'flex', gap: 12, marginTop: 12 },
  chat: { flex: 1, border: '1px solid #e2e2e2', borderRadius: 10, padding: 12, minHeight: 300, background: '#fafafa' },
  inspector: { width: 300, border: '1px solid #e2e2e2', borderRadius: 10, padding: 12, background: '#fff' },
  bubble: { maxWidth: '88%', padding: '8px 12px', borderRadius: 12, margin: '6px 0', fontSize: 14 },
  user: { marginLeft: 'auto', background: '#4f46e5', color: '#fff' }, bot: { background: '#fff', border: '1px solid #e2e2e2' },
  guard: { background: '#fef2f2', color: '#b91c1c', border: '1px solid #fecaca' },
  meta: { fontSize: 11, color: '#888', margin: '6px 0' },
  mem: { background: '#f8fafc', padding: 8, borderRadius: 6, fontSize: 11, whiteSpace: 'pre-wrap', maxHeight: 200, overflowY: 'auto' },
  ents: { fontSize: 11, color: '#3730a3', marginTop: 6 },
  inputRow: { display: 'flex', gap: 8, marginTop: 12 },
  input: { padding: '10px 12px', border: '1px solid #ccc', borderRadius: 8, fontSize: 14, boxSizing: 'border-box' },
  btn: { padding: '10px 18px', border: 'none', borderRadius: 8, background: '#4f46e5', color: '#fff', fontSize: 14, cursor: 'pointer' },
}
