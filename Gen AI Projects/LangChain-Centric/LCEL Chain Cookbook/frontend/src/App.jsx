import React, { useState, useEffect } from 'react'
import { run, health } from './api.js'

const DESCRIPTIONS = {
  simple: 'prompt → model → parser',
  route: 'RunnableBranch — digits route to a math chain',
  fallback: 'primary fails → .with_fallbacks(backup)',
  parallel: 'RunnableParallel — fan-out context + question',
  rag: 'parallel retrieve → prompt → model → parser',
}

export default function App() {
  const [recipes, setRecipes] = useState([])
  const [recipe, setRecipe] = useState('simple')
  const [question, setQuestion] = useState('what is the refund window?')
  const [res, setRes] = useState(null)

  useEffect(() => { health().then(h => setRecipes(h.recipes || [])) }, [])
  async function doRun() { setRes(await run(recipe, { question })) }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>LCEL Chain Cookbook</h1>
      <p style={S.sub}>Composable Runnables: pipe · branch · fallback · parallel · retrieval</p>

      <section style={S.card}>
        <div style={S.grid}>
          {recipes.map(r => (
            <button key={r} style={{ ...S.recipe, ...(r === recipe ? S.active : {}) }} onClick={() => setRecipe(r)}>
              <b>{r}</b><div style={S.desc}>{DESCRIPTIONS[r]}</div>
            </button>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
          <input style={{ ...S.input, flex: 1 }} value={question}
                 onChange={e => setQuestion(e.target.value)} onKeyDown={e => e.key === 'Enter' && doRun()} />
          <button style={S.btn} onClick={doRun}>Run</button>
        </div>
      </section>

      {res && (
        <section style={S.card}>
          {res.error ? <div style={S.err}>Error: {res.error}</div> : (
            <>
              <div style={S.meta}>recipe: {res.recipe} · {res.latency_ms} ms</div>
              <pre style={S.out}>{typeof res.output === 'string' ? res.output : JSON.stringify(res.output, null, 2)}</pre>
            </>
          )}
        </section>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 720, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  grid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: 8 },
  recipe: { textAlign: 'left', border: '1px solid #e5e5e5', borderRadius: 8, padding: 10, background: '#fafafa', cursor: 'pointer', fontSize: 13 },
  active: { borderColor: '#059669', background: '#ecfdf5' },
  desc: { fontSize: 11, color: '#666', marginTop: 4 },
  input: { padding: '8px 10px', border: '1px solid #ccc', borderRadius: 6, fontSize: 14, boxSizing: 'border-box' },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#059669', color: '#fff', fontSize: 14, cursor: 'pointer' },
  meta: { fontSize: 12, color: '#888', marginBottom: 6 },
  out: { background: '#0f172a', color: '#e2e8f0', padding: 12, borderRadius: 6, fontSize: 12, overflowX: 'auto', whiteSpace: 'pre-wrap' },
  err: { color: '#b91c1c' },
}
