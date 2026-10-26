import React, { useState } from 'react'
import { run } from './api.js'

export default function App() {
  const [params, setParams] = useState(7)
  const [vram, setVram] = useState(12)
  const [bits, setBits] = useState(4)
  const [res, setRes] = useState(null)

  const train = [{ instruction: 'q1', output: 'a1' }, { instruction: 'q2', output: 'a2' }]
  async function go() {
    setRes(await run({ train, model_params_b: +params, gpu_vram_gb: +vram, bits: +bits }))
  }

  return (
    <div style={S.page}>
      <h1 style={S.h1}>QLoRA on Consumer GPU</h1>
      <p style={S.sub}>4-bit quantized base + LoRA adapters · VRAM fit · quant-quality guard</p>

      <section style={S.card}>
        <div style={S.controls}>
          <label>model size (B) <input type="number" value={params} onChange={e => setParams(e.target.value)} style={S.num} /></label>
          <label>GPU VRAM (GB) <input type="number" value={vram} onChange={e => setVram(e.target.value)} style={S.num} /></label>
          <label>bits <select value={bits} onChange={e => setBits(e.target.value)}><option>4</option><option>8</option><option>16</option></select></label>
          <button style={S.btn} onClick={go}>Estimate + Train</button>
        </div>
        <p style={S.hint}>Try 7B/12GB (fits) vs 70B/12GB (OOM).</p>
      </section>

      {res && (
        <section style={S.card}>
          <div style={{ ...S.badge, ...(res.training.fits_in_vram ? S.ok : S.bad) }}>
            {res.training.fits_in_vram ? 'fits in VRAM' : 'OOM risk'}
          </div>
          <h3 style={S.h3}>VRAM breakdown (~{res.training.vram.total_gb} GB)</h3>
          <div style={S.vram}>
            {Object.entries(res.training.vram).filter(([k]) => k !== 'total_gb').map(([k, v]) =>
              <span key={k} style={S.chip}>{k.replace('_gb', '')}: {v} GB</span>)}
          </div>
          <h3 style={S.h3}>Quality (4-bit vs fp16)</h3>
          <div>quant {res.training.quant_quality} vs fp16 {res.training.fp16_quality} —
            {res.training.quality_ok ? ' within threshold ✓' : ' DROP exceeds threshold ✗'}</div>
          {res.training.warnings.length > 0 && res.training.warnings.map((w, i) =>
            <div key={i} style={S.warn}>⚠ {w}</div>)}
          <div style={S.data}>data kept: {res.data_report.kept} / {res.data_report.input}
            (dedup {res.data_report.dedup_removed})</div>
        </section>
      )}
    </div>
  )
}

const S = {
  page: { maxWidth: 720, margin: '32px auto', fontFamily: 'system-ui, sans-serif', color: '#1a1a1a', padding: '0 16px' },
  h1: { fontSize: 24, marginBottom: 4 }, sub: { color: '#666', marginTop: 0 }, h3: { fontSize: 14, marginBottom: 4 },
  card: { border: '1px solid #e2e2e2', borderRadius: 10, padding: 16, marginTop: 16, background: '#fff' },
  controls: { display: 'flex', gap: 14, alignItems: 'center', flexWrap: 'wrap', fontSize: 13 },
  num: { width: 60, marginLeft: 4, padding: '3px 6px', border: '1px solid #ccc', borderRadius: 4 },
  btn: { padding: '8px 16px', border: 'none', borderRadius: 6, background: '#c026d3', color: '#fff', fontSize: 14, cursor: 'pointer' },
  hint: { fontSize: 12, color: '#888', marginBottom: 0 },
  badge: { display: 'inline-block', fontSize: 11, borderRadius: 4, padding: '2px 8px', marginBottom: 10 },
  ok: { background: '#dcfce7', color: '#166534' }, bad: { background: '#fef2f2', color: '#b91c1c' },
  vram: { display: 'flex', gap: 6, flexWrap: 'wrap' },
  chip: { fontSize: 11, background: '#fae8ff', color: '#86198f', borderRadius: 4, padding: '2px 8px' },
  warn: { background: '#fef9c3', color: '#854d0e', padding: '4px 8px', borderRadius: 6, fontSize: 12, marginTop: 6 },
  data: { fontSize: 12, color: '#888', marginTop: 10 },
}
