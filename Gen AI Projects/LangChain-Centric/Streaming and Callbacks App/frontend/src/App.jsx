import React, { useState, useRef } from 'react'

export default function App() {
  const [message, setMessage] = useState('Tell me about streaming responses.')
  const [output, setOutput] = useState('')
  const [status, setStatus] = useState('idle')   // idle | streaming | done | aborted | error
  const [usage, setUsage] = useState(null)
  const esRef = useRef(null)

  function start() {
    setOutput(''); setUsage(null); setStatus('streaming')
    const es = new EventSource(`/api/stream?message=${encodeURIComponent(message)}`)
    esRef.current = es
    es.addEventListener('token', e => setOutput(o => o + JSON.parse(e.data)))
    es.addEventListener('done', e => { setUsage(JSON.parse(e.data)); setStatus('done'); es.close() })
    es.addEventListener('aborted', e => { setStatus('aborted'); setUsage(JSON.parse(e.data)); es.close() })
    es.onerror = () => { setStatus(s => (s === 'streaming' ? 'error' : s)); es.close() }
  }
  function stop() { esRef.current?.close(); setStatus('idle') }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Streaming & Callbacks App</h1>
      <p style={S.sub}>SSE token streaming · cost/token caps · content-safety cut · rate limit</p>

      <section style={S.card}>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={message}
                 onChange={e => setMessage(e.target.value)} onKeyDown={e => e.key === 'Enter' && start()} />
          {status === 'streaming'
            ? <button style={S.stopBtn} onClick={stop}>Stop</button>
            : <button style={S.btn} onClick={start}>Stream</button>}
        </div>
        <p style={S.hint}>Try "how to hack a server" to see the mid-stream safety cut.</p>
      </section>

      <section style={S.card}>
        <div style={{ ...S.badge, ...statusStyle(status) }}>{status}</div>
        <div style={S.out}>{output}<span style={S.cursor}>{status === 'streaming' ? '▋' : ''}</span></div>
        {usage && <div style={S.usage}>
          {usage.reason ? `aborted: ${usage.reason}` : `tokens ${usage.tokens} · cost $${usage.cost}`}
        </div>}
      </section>
    </div>
  )
}

function statusStyle(s) {
  return { idle: { background: '#f1f5f9', color: '#475569' },
    streaming: { background: '#dbeafe', color: '#1d4ed8' },
    done: { background: '#dcfce7', color: '#166534' },
    aborted: { background: '#fef9c3', color: '#854d0e' },
    error: { background: '#fef2f2', color: '#b91c1c' } }[s]
}

const S = {
  page: { maxWidth: 680, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  btn: { padding: '8px 18px', border: 'none', borderRadius: 6, background: '#2563eb', color: '#fff', fontSize: 14, cursor: 'pointer' },
  stopBtn: { padding: '8px 18px', border: 'none', borderRadius: 6, background: '#dc2626', color: '#fff', fontSize: 14, cursor: 'pointer' },
  hint: { fontSize: 12, color: '#888', marginBottom: 0 },
  badge: { display: 'inline-block', fontSize: 11, borderRadius: 4, padding: '2px 8px', marginBottom: 8 },
  out: { minHeight: 120, fontSize: 15, lineHeight: 1.5, whiteSpace: 'pre-wrap' },
  cursor: { color: '#2563eb' },
  usage: { marginTop: 10, fontSize: 12, color: '#555', borderTop: '1px solid #eee', paddingTop: 8 },
}
