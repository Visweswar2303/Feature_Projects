import React, { useState } from 'react'
import { ingest, summarize, ask } from './api.js'

const SAMPLE = `The water cycle moves water through evaporation, condensation, and precipitation. \
Evaporation turns liquid water into vapor using heat from the sun. \
Condensation forms clouds when vapor cools high in the atmosphere. \
Precipitation returns water to the surface as rain or snow. \
Photosynthesis is a separate process where plants convert sunlight into energy. \
Plants absorb carbon dioxide and release oxygen during photosynthesis.`

export default function App() {
  const [text, setText] = useState(SAMPLE)
  const [built, setBuilt] = useState(null)
  const [sum, setSum] = useState(null)
  const [q, setQ] = useState('How do clouds form?')
  const [ans, setAns] = useState(null)

  async function doIngest() { setSum(null); setAns(null); setBuilt(await ingest(text)) }
  async function doSummarize() { setSum(await summarize()) }
  async function doAsk() { setAns(await ask(q)) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>Long-Document Summarizer</h1>
      <p style={S.sub}>Hierarchical chunking · small-to-big retrieval · map-reduce · faithfulness + coverage</p>

      <section style={S.card}>
        <h2 style={S.h2}>1 · Document</h2>
        <textarea style={S.textarea} rows={6} value={text} onChange={e => setText(e.target.value)} />
        <button style={S.btn} onClick={doIngest}>Ingest</button>
        {built && <span style={S.note}>{built.parents} parents · {built.children} children</span>}
      </section>

      {built && <section style={S.card}>
        <h2 style={S.h2}>2 · Summarize</h2>
        <button style={S.btn} onClick={doSummarize}>Summarize</button>
        {sum && <div style={{ marginTop: 10 }}>
          <Meter label="faithfulness" v={sum.faithfulness} />
          <Meter label="coverage" v={sum.coverage} />
          {sum.warnings?.length > 0 && <div style={S.warn}>⚠ {sum.warnings.join(', ')}</div>}
          <p style={S.answer}>{sum.summary}</p>
          <h3 style={S.h3}>Per-section</h3>
          {sum.sections.map((s, i) => <div key={i} style={S.cite}><b>{s.section}:</b> {s.summary}</div>)}
        </div>}
      </section>}

      {built && <section style={S.card}>
        <h2 style={S.h2}>3 · Ask</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...S.input, flex: 1 }} value={q} onChange={e => setQ(e.target.value)}
                 onKeyDown={e => e.key === 'Enter' && doAsk()} />
          <button style={S.btn} onClick={doAsk}>Ask</button>
        </div>
        {ans?.guardrail && <div style={{ ...S.warn, marginTop: 8 }}>🛡 {ans.guardrail}</div>}
        {ans && ans.refused && <div style={S.refusal}>Couldn't find this in the document.</div>}
        {ans && !ans.refused && !ans.guardrail && <div style={{ marginTop: 8 }}>
          <Meter label="faithfulness" v={ans.faithfulness} />
          <p style={S.answer}>{ans.answer}</p>
          {ans.citations.map(c => <div key={c.n} style={S.cite}><b>[{c.n}] {c.section}:</b> “{c.snippet}…”</div>)}
        </div>}
      </section>}
    </div>
  )
}

function Meter({ label, v }) {
  const pct = Math.round((v ?? 0) * 100)
  const col = pct >= 50 ? '#16a34a' : '#d97706'
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, margin: '4px 0', fontSize: 12 }}>
      <span style={{ width: 90, color: '#555' }}>{label}</span>
      <div style={{ flex: 1, background: '#eee', borderRadius: 4, height: 8 }}>
        <div style={{ width: `${pct}%`, background: col, height: 8, borderRadius: 4 }} />
      </div>
      <span style={{ width: 36, textAlign: 'right' }}>{pct}%</span>
    </div>
  )
}

const S = {
  page: { maxWidth: 760, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 26, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  h2: { fontSize: 16, marginTop: 0 }, h3: { fontSize: 14, marginBottom: 6 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  textarea: { width: '100%', padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box', marginBottom: 8 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#2563eb', color: '#fff', fontSize: 14, cursor: 'pointer' },
  note: { marginLeft: 10, color: '#15803d', fontSize: 13 },
  answer: { lineHeight: 1.5, fontSize: 15 },
  cite: { borderLeft: '3px solid #2563eb', paddingLeft: 10, margin: '6px 0', fontSize: 13 },
  refusal: { background: '#fff7ed', color: '#9a3412', padding: 10, borderRadius: 6, marginTop: 8 },
  warn: { background: '#fef9c3', color: '#854d0e', padding: '4px 8px', borderRadius: 6, fontSize: 12, margin: '6px 0' },
}
