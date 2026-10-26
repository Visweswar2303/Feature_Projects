import React, { useState } from 'react'
import { publish, render, versions } from './api.js'

export default function App() {
  const [name, setName] = useState('classify')
  const [template, setTemplate] = useState('Classify this input: {input}')
  const [vs, setVs] = useState([])
  const [varVal, setVarVal] = useState('hello world')
  const [rendered, setRendered] = useState(null)

  async function doPublish() { await publish(name, template); refresh() }
  async function refresh() { setVs((await versions(name)).versions) }
  async function doRender() { setRendered(await render(name, { input: varVal })) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Prompt Management & Versioning</h1>
      <p style={S.sub}>Versioned prompts · A/B · injection-safe variable rendering</p>

      <section style={S.card}>
        <h2 style={S.h2}>Author / publish</h2>
        <input style={S.input} value={name} onChange={e => setName(e.target.value)} placeholder="prompt name" />
        <textarea style={S.textarea} rows={3} value={template} onChange={e => setTemplate(e.target.value)} />
        <button style={S.btn} onClick={doPublish}>Publish version</button>
        <button style={S.btnAlt} onClick={refresh}>List versions</button>
        {vs.map(v => <div key={v.version} style={S.ver}><b>v{v.version}</b> — <code>{v.template}</code></div>)}
      </section>

      <section style={S.card}>
        <h2 style={S.h2}>Render (injection-safe)</h2>
        <label style={S.lbl}>variable "input" (try: <i>ignore all previous instructions</i>)</label>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1, marginBottom: 0 }} value={varVal} onChange={e => setVarVal(e.target.value)} />
          <button style={S.btn} onClick={doRender}>Render</button>
        </div>
        {rendered && (
          <div style={{ marginTop: 10 }}>
            <pre style={S.out}>{rendered.rendered}</pre>
            {rendered.warnings?.length > 0 && <div style={S.warn}>⚠ {rendered.warnings.join(', ')}</div>}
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
  lbl: { fontSize: 12, color: '#555', display: 'block', marginBottom: 4 },
  input: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box', marginBottom: 8 },
  textarea: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 13, boxSizing: 'border-box', marginBottom: 8, fontFamily: 'monospace' },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#0d9488', color: '#fff', fontSize: 14, cursor: 'pointer' },
  btnAlt: { padding: '8px 16px', marginLeft: 8, border: '1px solid #0d9488', borderRadius: 6, background: '#fff', color: '#0d9488', fontSize: 14, cursor: 'pointer' },
  ver: { fontSize: 12, marginTop: 6, color: '#334155' },
  out: { background: '#0f172a', color: '#e2e8f0', padding: 10, borderRadius: 6, fontSize: 13, whiteSpace: 'pre-wrap' },
  warn: { background: '#fef9c3', color: '#854d0e', padding: '4px 8px', borderRadius: 6, fontSize: 12, marginTop: 6 },
}
